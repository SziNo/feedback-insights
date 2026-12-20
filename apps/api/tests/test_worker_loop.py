"""The worker loop (rounds, shutdown, backoff) and its health server."""

import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import timedelta

import pytest
from sqlalchemy import Engine, create_engine

from feedback_insights.queue.base import Message, QueueError
from feedback_insights.worker.health import HealthServer
from feedback_insights.worker.loop import Worker
from tests.memory_queue import RecordingQueue
from tests.worker_support import NOW, Clock, CountingProvider, add_item, add_items, statuses


def make_worker(db: Engine, queue: RecordingQueue, dlq: RecordingQueue) -> Worker:
    return Worker(
        db,
        queue,
        dlq,
        CountingProvider(),
        clock=Clock(),
        visibility_seconds=120,
        stale_minutes=30,
        dispatch_interval_seconds=5,
        batch_size=10,
        mask=True,
    )


@pytest.mark.mysql
def test_a_round_dispatches_then_the_next_tags(db: Engine) -> None:
    ids = add_items(db, 3)
    queue, dlq = RecordingQueue(), RecordingQueue()
    worker = make_worker(db, queue, dlq)
    stop = threading.Event()

    worker.run_once(stop)
    assert statuses(db, ids) == ["queued"] * 3

    queue.deliver(*queue.sent_ids())  # what SQS would hand back
    worker.run_once(stop)
    assert statuses(db, ids) == ["done"] * 3
    assert len(queue.deleted) == 3


@pytest.mark.mysql
def test_the_drain_runs_before_the_dispatcher(db: Engine) -> None:
    # After a long outage: the item's message is in the dead-letter queue, and the
    # item looks stuck. It must become failed, not be sent once more.
    item = add_item(db, status="queued", changed=NOW - timedelta(hours=2))
    queue, dlq = RecordingQueue(), RecordingQueue()
    dlq.deliver(item)

    make_worker(db, queue, dlq).run_once(threading.Event())

    assert statuses(db, [item]) == ["failed"]
    assert queue.sent == []


class StopOnReceive(RecordingQueue):
    """SIGTERM arrives while the long poll waits."""

    stop: threading.Event | None = None

    def receive(
        self, max_messages: int, wait_seconds: int, visibility_seconds: int
    ) -> list[Message]:
        assert self.stop is not None
        self.stop.set()
        return super().receive(max_messages, wait_seconds, visibility_seconds)


@pytest.mark.mysql
def test_messages_received_after_sigterm_are_handed_back(db: Engine) -> None:
    item = add_item(db, status="queued")
    queue, dlq = StopOnReceive(), RecordingQueue()
    stop = threading.Event()
    queue.stop = stop
    messages = queue.deliver(item)

    make_worker(db, queue, dlq).run(stop)

    assert queue.released == messages
    assert queue.deleted == []
    assert statuses(db, [item]) == ["queued"]  # unstarted, untouched


class RecordingEvent(threading.Event):
    """Records the backoff waits instead of sleeping; stops after a few."""

    def __init__(self, stop_after: int) -> None:
        super().__init__()
        self.waits: list[float] = []
        self.stop_after = stop_after

    def wait(self, timeout: float | None = None) -> bool:
        assert timeout is not None
        self.waits.append(timeout)
        if len(self.waits) >= self.stop_after:
            self.set()
        return self.is_set()


class FailingQueue(RecordingQueue):
    def receive(
        self, max_messages: int, wait_seconds: int, visibility_seconds: int
    ) -> list[Message]:
        raise QueueError("receive_message", "EndpointConnectionError")


@pytest.mark.mysql
def test_errors_back_off_and_the_loop_goes_on(db: Engine) -> None:
    stop = RecordingEvent(stop_after=7)
    make_worker(db, FailingQueue(), RecordingQueue()).run(stop)
    assert stop.waits == [1, 2, 4, 8, 16, 30, 30]


def test_a_database_outage_does_not_stop_the_loop() -> None:
    # Nothing listens on port 1: every round fails at the database.
    engine = create_engine("mysql+pymysql://u:p@127.0.0.1:1/x", connect_args={"connect_timeout": 1})
    stop = RecordingEvent(stop_after=3)
    worker = make_worker(engine, RecordingQueue(), RecordingQueue())
    worker.run(stop)
    assert stop.waits == [1, 2, 4]
    engine.dispose()


# --- the health server -------------------------------------------------------------


def get(port: int, path: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


@pytest.fixture
def unreachable_engine() -> Iterator[Engine]:
    engine = create_engine("mysql+pymysql://u:p@127.0.0.1:1/x", connect_args={"connect_timeout": 1})
    yield engine
    engine.dispose()


def serve(engine: Engine, age: list[float]) -> HealthServer:
    server = HealthServer(0, engine, beat_age=lambda: age[0], max_beat_age=180)
    server.start()
    return server


def test_healthz_follows_the_loops_heartbeat(unreachable_engine: Engine) -> None:
    age = [3.0]
    server = serve(unreachable_engine, age)
    try:
        assert get(server.port, "/healthz") == (200, '{"status":"ok"}')
        age[0] = 181.0  # the loop has not started a round for too long
        assert get(server.port, "/healthz") == (503, '{"status":"stuck"}')
    finally:
        server.stop()


def test_readyz_needs_the_database(unreachable_engine: Engine) -> None:
    server = serve(unreachable_engine, [0.0])
    try:
        # The loop is alive (healthz 200) while the database is down (readyz 503).
        assert get(server.port, "/healthz")[0] == 200
        assert get(server.port, "/readyz") == (503, '{"status":"unavailable"}')
        assert get(server.port, "/nope")[0] == 404
    finally:
        server.stop()


@pytest.mark.mysql
def test_readyz_and_metrics_with_a_database(db: Engine) -> None:
    server = serve(db, [0.0])
    try:
        assert get(server.port, "/readyz") == (200, '{"status":"ok"}')
        status, body = get(server.port, "/metrics")
        assert status == 200
        assert "worker_items_total" in body
        assert "provider_call_duration_seconds" in body
    finally:
        server.stop()
