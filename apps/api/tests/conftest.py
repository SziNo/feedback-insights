"""Shared test fixtures.

Database tests run against a real MySQL, the same version as production (the
lesson of the helpdesk project: the tests that found real bugs used a real
database). Start one with:

    docker run -d --name feedback-insights-test-mysql -p 3307:3306 \\
      -e MYSQL_ROOT_PASSWORD=test-only-password -e MYSQL_DATABASE=feedback_test mysql:9.7
    export TEST_DATABASE_URL='mysql+pymysql://root:test-only-password@127.0.0.1:3307/feedback_test'
"""

import os
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, make_url, text

from feedback_insights import migrate
from feedback_insights.app import create_app
from feedback_insights.db import create_db_engine
from feedback_insights.settings import Settings

# The base environment of a valid configuration; tests override single values.
BASE_ENV = {
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "3306",
    "DB_NAME": "feedback",
    "DB_USER": "app",
    "DB_PASSWORD": "not-a-real-password",
}


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # A developer's own DB_* variables must not leak into the tests.
    for name in list(os.environ):
        if name.startswith(("DB_", "TRUSTED_PROXY_", "LOG_LEVEL", "PORT")):
            monkeypatch.delenv(name)


@pytest.fixture
def make_settings(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Settings]:
    def _make(**overrides: str) -> Settings:
        for key, value in {**BASE_ENV, **overrides}.items():
            monkeypatch.setenv(key, value)
        return Settings()  # type: ignore[call-arg]

    return _make


@pytest.fixture
def mysql_env() -> dict[str, str]:
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        if os.environ.get("CI"):
            # In CI a missing database is an error, never a silent skip.
            pytest.fail("TEST_DATABASE_URL is not set in CI")
        pytest.skip("TEST_DATABASE_URL is not set (see tests/conftest.py)")
    url = make_url(raw)
    return {
        "DB_HOST": url.host or "127.0.0.1",
        "DB_PORT": str(url.port or 3306),
        "DB_NAME": url.database or "",
        "DB_USER": url.username or "",
        "DB_PASSWORD": url.password or "",
    }


def make_client(app: FastAPI, **kwargs: Any) -> TestClient:
    # raise_server_exceptions=False: we want to see the 500 response the client
    # would get, not the exception itself.
    return TestClient(app, raise_server_exceptions=False, **kwargs)


@pytest.fixture
def app(make_settings: Callable[..., Settings]) -> FastAPI:
    return create_app(make_settings())


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with make_client(app) as test_client:
        yield test_client


@pytest.fixture
def mysql_engine(
    make_settings: Callable[..., Settings], mysql_env: dict[str, str]
) -> Iterator[Engine]:
    engine = create_db_engine(make_settings(**mysql_env))
    yield engine
    engine.dispose()


@pytest.fixture
def db(mysql_engine: Engine) -> Iterator[Engine]:
    """A database at the newest schema, with no feedback rows before and after the test."""
    migrate.upgrade(mysql_engine)
    with mysql_engine.begin() as conn:
        conn.execute(text("DELETE FROM feedback"))
    yield mysql_engine
    with mysql_engine.begin() as conn:
        conn.execute(text("DELETE FROM feedback"))
