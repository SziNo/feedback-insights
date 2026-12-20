"""Prometheus metrics.

The `route` label is the route template (`/api/items/{item_id}`), never the raw
path: raw paths would create a new time series for every id and overload
Prometheus. Requests that match no route share the label "unmatched".
"""

from prometheus_client import Counter, Histogram

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "HTTP requests handled, by method, route template and status code.",
    ["method", "route", "status"],
)

HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Time to handle an HTTP request, by method and route template.",
    ["method", "route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Login attempts by result (ok, bad_credentials, ip_limited): a jump in failures
# is the first sign of password guessing.
AUTH_LOGINS = Counter(
    "auth_logins_total",
    "Login attempts, by result.",
    ["result"],
)

# Imported rows by result (new, duplicate, invalid): a file that is mostly
# duplicates or invalid rows shows up here before anyone complains.
IMPORT_ROWS = Counter(
    "import_rows_total",
    "Rows of CSV imports, by result.",
    ["result"],
)

# Exports, counted; who exported what is in the export_log table.
EXPORTS = Counter(
    "exports_total",
    "CSV exports of the feedback list.",
)
