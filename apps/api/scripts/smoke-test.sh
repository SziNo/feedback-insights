#!/usr/bin/env bash
# Smoke test of the built image, the way the platform will run it:
# read-only root filesystem, a writable /tmp only, no capabilities.
#
# Checks: it starts and answers /healthz; it runs as UID 10001; its logs are JSON;
# on SIGTERM it finishes a request in flight and exits within 25 seconds.
#
# Usage: scripts/smoke-test.sh <image>   (needs docker, curl, python3)
set -euo pipefail

IMAGE="${1:?usage: $0 <image>}"
PREFIX="fi-smoke-$$"
NET="$PREFIX-net"
PORT="${SMOKE_PORT:-18080}"

cleanup() {
  docker rm -f "$PREFIX-app" "$PREFIX-db" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  docker logs "$PREFIX-app" >&2 || true
  exit 1
}

docker network create "$NET" >/dev/null

# A "database" that accepts the connection and never answers: /readyz then waits
# for the driver's read timeout (10 s), which gives us a request in flight when
# the SIGTERM arrives. A real MySQL would answer too fast to test the drain.
docker run -d --name "$PREFIX-db" --network "$NET" --entrypoint python "$IMAGE" -c '
import socket
s = socket.socket(); s.bind(("0.0.0.0", 3306)); s.listen()
conns = []
while True:
    conns.append(s.accept()[0])
' >/dev/null

docker run -d --name "$PREFIX-app" --network "$NET" \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  -p "127.0.0.1:$PORT:8080" \
  -e DB_HOST="$PREFIX-db" -e DB_NAME=smoke -e DB_USER=smoke -e DB_PASSWORD=smoke-only \
  "$IMAGE" >/dev/null

for _ in $(seq 1 40); do
  curl -fs "http://127.0.0.1:$PORT/healthz" >/dev/null && break
  sleep 0.5
done
curl -fs "http://127.0.0.1:$PORT/healthz" >/dev/null || fail "/healthz did not answer"
echo "ok: /healthz answers"

uid="$(docker exec "$PREFIX-app" id -u)"
[[ "$uid" == "10001" ]] || fail "runs as UID $uid, not 10001"
echo "ok: runs as UID 10001"

docker logs "$PREFIX-app" 2>&1 | while read -r line; do
  python3 -c 'import json, sys; json.loads(sys.argv[1])' "$line" || fail "not a JSON log line: $line"
done
echo "ok: log lines are JSON"

result_file="$(mktemp)"
curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/readyz" >"$result_file" &
curl_pid=$!
sleep 0.5

start=$(date +%s)
docker stop --time 30 "$PREFIX-app" >/dev/null # sends SIGTERM, then waits
elapsed=$(($(date +%s) - start))
wait "$curl_pid" || true

status="$(cat "$result_file")"
exit_code="$(docker inspect "$PREFIX-app" --format '{{.State.ExitCode}}')"
[[ "$status" == "503" ]] || fail "the request in flight got '$status', expected a finished 503"
[[ "$elapsed" -lt 25 ]] || fail "shutdown took ${elapsed}s (limit 25s)"
[[ "$exit_code" == "0" ]] || fail "exit code $exit_code after SIGTERM"
echo "ok: SIGTERM finished the request in flight and exited 0 after ${elapsed}s"
