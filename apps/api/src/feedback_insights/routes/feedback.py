"""The feedback list, one item, the CSV export, and the values the filters offer.

Analysts and admins alike. The list and the export take the same filter
parameters through one dependency, and build the same query (feedback/query.py).
"""

import csv
import io
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from feedback_insights.api_models import ApiModel, UtcDatetime
from feedback_insights.auth.deps import CurrentUser, Db, Now
from feedback_insights.errors import ApiError
from feedback_insights.feedback.query import (
    FeedbackFilter,
    SearchTermsError,
    SortKey,
    build_conditions,
    feedback_select,
    with_search,
)
from feedback_insights.metrics import EXPORTS
from feedback_insights.models import ExportLog, Feedback, Topic
from feedback_insights.vocabulary import (
    Channel,
    Sentiment,
    Status,
    TopicCode,
    TopicSource,
    Urgency,
)

router = APIRouter(prefix="/feedback", tags=["feedback"])
lists_router = APIRouter(tags=["feedback"])
audit = logging.getLogger("audit")

EXCERPT_CHARS = 280
EXPORT_BATCH = 500


# --- response models ----------------------------------------------------------------


class TopicOut(ApiModel):
    code: TopicCode
    label: str


class FeedbackTopicOut(TopicOut):
    source: TopicSource
    # None for a person's tag.
    confidence: float | None


class FeedbackItemOut(ApiModel):
    id: int
    external_id: str | None
    channel: Channel
    product: str | None
    received_at: UtcDatetime
    rating: int | None
    status: Status
    sentiment: Sentiment | None
    # A number in JSON, not the string a Decimal would become.
    sentiment_score: float | None
    urgency: Urgency | None
    summary: str | None
    human_reviewed: bool
    topics: list[TopicCode]
    # The start of the text; the whole text is in the item's detail.
    excerpt: str


class FeedbackPage(ApiModel):
    items: list[FeedbackItemOut]
    total: int
    page: int
    page_size: int


class FeedbackDetailOut(ApiModel):
    id: int
    external_id: str | None
    channel: Channel
    product: str | None
    language: str
    text: str
    received_at: UtcDatetime
    rating: int | None
    status: Status
    sentiment: Sentiment | None
    sentiment_score: float | None
    urgency: Urgency | None
    summary: str | None
    topics: list[FeedbackTopicOut]
    human_reviewed: bool
    processed_at: UtcDatetime | None
    model_id: str | None
    prompt_version: str | None
    import_job_id: int | None
    created_at: UtcDatetime


def _score(value: Decimal | None) -> float | None:
    return float(value) if value is not None else None


def _excerpt(text: str) -> str:
    return text if len(text) <= EXCERPT_CHARS else text[: EXCERPT_CHARS - 1].rstrip() + "…"


def _topic_codes(item: Feedback) -> list[TopicCode]:
    return [
        TopicCode(link.topic.code) for link in sorted(item.topic_links, key=lambda x: x.topic_id)
    ]


def _item_out(item: Feedback) -> FeedbackItemOut:
    return FeedbackItemOut(
        id=item.id,
        external_id=item.external_id,
        channel=item.channel,
        product=item.product,
        received_at=item.received_at,
        rating=item.rating,
        status=item.status,
        sentiment=item.sentiment,
        sentiment_score=_score(item.sentiment_score),
        urgency=item.urgency,
        summary=item.summary,
        human_reviewed=item.human_reviewed,
        topics=_topic_codes(item),
        excerpt=_excerpt(item.text),
    )


# --- the filter parameters ----------------------------------------------------------


def _naive_utc(value: datetime | None) -> datetime | None:
    # A time with a zone is converted; one without is taken as UTC, as the
    # database holds it.
    if value is None or value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def feedback_filter(
    received_from: Annotated[
        datetime | None, Query(alias="from", description="received at or after (inclusive)")
    ] = None,
    received_to: Annotated[
        datetime | None, Query(alias="to", description="received before (exclusive)")
    ] = None,
    channel: Annotated[list[Channel] | None, Query()] = None,
    product: Annotated[list[str] | None, Query()] = None,
    sentiment: Annotated[list[Sentiment] | None, Query()] = None,
    urgency: Annotated[list[Urgency] | None, Query()] = None,
    status: Annotated[list[Status] | None, Query()] = None,
    topic: Annotated[list[TopicCode] | None, Query(description="any of these topics")] = None,
    human_reviewed: Annotated[bool | None, Query(alias="humanReviewed")] = None,
    mismatch: Annotated[bool, Query(description="stars and sentiment disagree")] = False,
    q: Annotated[str | None, Query(max_length=200, description="words in the text")] = None,
) -> FeedbackFilter:
    try:
        return with_search(
            FeedbackFilter(
                received_from=_naive_utc(received_from),
                received_to=_naive_utc(received_to),
                channels=tuple(channel or ()),
                products=tuple(product or ()),
                sentiments=tuple(sentiment or ()),
                urgencies=tuple(urgency or ()),
                statuses=tuple(status or ()),
                topics=tuple(topic or ()),
                human_reviewed=human_reviewed,
                mismatch=mismatch,
                q=q,
            )
        )
    except SearchTermsError as exc:
        raise ApiError(422, "bad_search", str(exc)) from None


Filter = Annotated[FeedbackFilter, Depends(feedback_filter)]


def sort_key(f: Filter, sort: Annotated[SortKey, Query()] = SortKey.RECEIVED_AT_DESC) -> SortKey:
    if sort is SortKey.RELEVANCE and f.fulltext is None:
        raise ApiError(422, "bad_sort", "Sorting by relevance needs a search (q).")
    return sort


Sort = Annotated[SortKey, Depends(sort_key)]


def _count(db: Session, f: FeedbackFilter) -> int:
    return db.scalar(select(func.count()).select_from(Feedback).where(*build_conditions(f))) or 0


# --- the routes ---------------------------------------------------------------------


@router.get("")
def list_feedback(
    user: CurrentUser,
    db: Db,
    f: Filter,
    sort: Sort,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 25,
) -> FeedbackPage:
    total = _count(db, f)
    items = db.scalars(feedback_select(f, sort).offset((page - 1) * page_size).limit(page_size))
    return FeedbackPage(
        items=[_item_out(i) for i in items], total=total, page=page, page_size=page_size
    )


# --- the export ---------------------------------------------------------------------

EXPORT_COLUMNS = (
    "id",
    "external_id",
    "channel",
    "product",
    "received_at",
    "rating",
    "text",
    "status",
    "sentiment",
    "sentiment_score",
    "urgency",
    "topics",
    "summary",
    "human_reviewed",
)
# A spreadsheet runs a cell that starts with one of these as a formula. OWASP:
# put a ' in front. Only text cells: a negative number (sentiment_score) must
# stay a number.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: object) -> object:
    if isinstance(value, str) and value.startswith(FORMULA_STARTS):
        return "'" + value
    return value


def _export_row(item: Feedback) -> list[object]:
    values: list[object] = [
        item.id,
        item.external_id or "",
        item.channel.value,
        item.product or "",
        item.received_at.isoformat() + "Z",
        item.rating if item.rating is not None else "",
        item.text,
        item.status.value,
        item.sentiment.value if item.sentiment else "",
        item.sentiment_score if item.sentiment_score is not None else "",
        item.urgency.value if item.urgency else "",
        ";".join(_topic_codes(item)),
        item.summary or "",
        "true" if item.human_reviewed else "false",
    ]
    return [safe_cell(v) for v in values]


def _csv_lines(engine: Engine, f: FeedbackFilter, sort: SortKey) -> Iterator[bytes]:
    """The file, written a batch at a time, so a large export never sits in memory.

    Its own database session: the request's session (a dependency) belongs to the
    request, and the stream goes on after the endpoint has returned.

    Batches by LIMIT/OFFSET, not one streamed result (yield_per): with PyMySQL a
    streamed result is an unbuffered cursor, and the topics' query for a batch
    on the same connection abandons it; the first version of this export
    stopped after 500 rows. All batches run in one transaction, and InnoDB's
    REPEATABLE READ (MySQL's default) gives each the same snapshot, so items
    imported during the export cannot shift a page and repeat or skip a row.
    """
    buffer = io.StringIO()
    # RFC 4180 line ends; the BOM makes Excel read the file as UTF-8.
    writer = csv.writer(buffer, lineterminator="\r\n")
    buffer.write("\ufeff")
    writer.writerow(EXPORT_COLUMNS)
    with Session(engine) as db:
        offset = 0
        while True:
            batch = db.scalars(feedback_select(f, sort).offset(offset).limit(EXPORT_BATCH)).all()
            for item in batch:
                writer.writerow(_export_row(item))
            yield buffer.getvalue().encode()
            buffer.seek(0)
            buffer.truncate()
            if len(batch) < EXPORT_BATCH:
                break
            offset += EXPORT_BATCH
            # The written items are not needed again: memory stays at one batch.
            db.expunge_all()


# Registered before "/{feedback_id}": routes match in order, and that one would
# otherwise take "export.csv" as an id (and answer 422).
@router.get("/export.csv", response_class=StreamingResponse)
def export_feedback(
    request: Request, user: CurrentUser, db: Db, now: Now, f: Filter, sort: Sort
) -> StreamingResponse:
    row_count = _count(db, f)
    # Logged before the first byte is sent: an export that breaks off half way
    # was still an export. The count is taken just before the stream starts.
    db.add(ExportLog(user_id=user.id, filters=f.as_log(), row_count=row_count, created_at=now))
    db.commit()
    EXPORTS.inc()
    audit.info(
        "feedback exported",
        extra={"actorId": user.id, "rowCount": row_count, "filters": f.as_log()},
    )
    filename = f"feedback-export-{now:%Y%m%d-%H%M%S}.csv"
    return StreamingResponse(
        _csv_lines(request.app.state.engine, f, sort),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{feedback_id}")
def get_feedback(feedback_id: int, user: CurrentUser, db: Db) -> FeedbackDetailOut:
    item = db.get(Feedback, feedback_id)
    if item is None:
        raise ApiError(404, "not_found", "No such feedback item.")
    links = sorted(item.topic_links, key=lambda x: x.topic_id)
    return FeedbackDetailOut(
        id=item.id,
        external_id=item.external_id,
        channel=item.channel,
        product=item.product,
        language=item.language,
        text=item.text,
        received_at=item.received_at,
        rating=item.rating,
        status=item.status,
        sentiment=item.sentiment,
        sentiment_score=_score(item.sentiment_score),
        urgency=item.urgency,
        summary=item.summary,
        topics=[
            FeedbackTopicOut(
                code=TopicCode(link.topic.code),
                label=link.topic.label,
                source=link.source,
                confidence=_score(link.confidence),
            )
            for link in links
        ],
        human_reviewed=item.human_reviewed,
        processed_at=item.processed_at,
        model_id=item.model_id,
        prompt_version=item.prompt_version,
        import_job_id=item.import_job_id,
        created_at=item.created_at,
    )


# --- what the filters offer ---------------------------------------------------------


@lists_router.get("/topics")
def list_topics(user: CurrentUser, db: Db) -> list[TopicOut]:
    return [
        TopicOut(code=TopicCode(t.code), label=t.label)
        for t in db.scalars(select(Topic).order_by(Topic.id))
    ]


@lists_router.get("/products")
def list_products(user: CurrentUser, db: Db) -> list[str]:
    # The product index makes this a walk over the index, not the table.
    return [
        p
        for p in db.scalars(
            select(Feedback.product)
            .where(Feedback.product.is_not(None))
            .distinct()
            .order_by(Feedback.product)
        )
        if p is not None
    ]
