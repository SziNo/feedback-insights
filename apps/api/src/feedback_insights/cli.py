"""The single entry point of the image: `feedback-insights <command>`.

One image runs as several processes on the platform (api now; worker, migrate and
digest in later phases); the command decides which. argparse is enough for a few
subcommands and adds no dependency.
"""

import argparse
import json
import logging
import sys

import uvicorn
from pydantic import ValidationError

from feedback_insights.app import create_app
from feedback_insights.logs import configure_logging
from feedback_insights.settings import Settings

# The platform gives a pod 30 seconds after SIGTERM before it is killed; the
# brief's budget is 25. uvicorn stops taking connections at once and waits at
# most this long for running requests.
GRACEFUL_SHUTDOWN_SECONDS = 20


def load_settings() -> Settings:
    try:
        return Settings()  # type: ignore[call-arg]  # values come from the environment
    except ValidationError as exc:
        # One readable JSON line naming the bad variables, then exit 1. Only
        # field names and messages are printed, never the values: one of them
        # may be the database password.
        problems = [
            {"variable": "_".join(str(p) for p in err["loc"]).upper(), "problem": err["msg"]}
            for err in exc.errors()
        ]
        print(
            json.dumps({"level": "error", "message": "invalid configuration", "errors": problems}),
            file=sys.stderr,
        )
        raise SystemExit(1) from None


def run_api() -> None:
    settings = load_settings()
    configure_logging(settings.log_level)
    logging.getLogger("startup").info("starting api", extra={"port": settings.port})
    uvicorn.run(
        create_app(settings),
        host="0.0.0.0",  # noqa: S104  # inside a container: the pod network must reach it
        port=settings.port,
        # We read X-Forwarded-For ourselves, only from trusted proxies.
        proxy_headers=False,
        # Our own request log replaces uvicorn's plain-text access log.
        access_log=False,
        server_header=False,
        log_config=None,
        timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_SECONDS,
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="feedback-insights")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("api", help="run the HTTP API on port 8080")
    args = parser.parse_args(argv)

    if args.command == "api":
        run_api()


if __name__ == "__main__":
    main()
