"""DAG repository sync state shared by the DAG processor (bundle) and the api-server (deploy API).

One row per bundle: the desired revision (a pin, or none = track the branch), the request that set it, what the
DAG processor last applied, and its last fetch result. Pin / unpin requests are kept by idempotency key.
Timestamps are ISO-8601 UTC strings.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import text

SYNC_DDL = """CREATE TABLE IF NOT EXISTS tangram_dag_sync (
    bundle VARCHAR(250) PRIMARY KEY,
    desired_revision VARCHAR(64),
    desired_request VARCHAR(64),
    applied_request VARCHAR(64),
    apply_error TEXT,
    applied_at VARCHAR(40),
    synced_revision VARCHAR(64),
    branch_revision VARCHAR(64),
    last_sync_at VARCHAR(40),
    last_error TEXT,
    last_error_at VARCHAR(40)
)"""

REQUEST_DDL = """CREATE TABLE IF NOT EXISTS tangram_dag_pin_request (
    idempotency_key VARCHAR(200) PRIMARY KEY,
    request_id VARCHAR(64) NOT NULL,
    bundle VARCHAR(250) NOT NULL,
    action VARCHAR(10) NOT NULL,
    revision VARCHAR(64),
    dag_id VARCHAR(250),
    requested_at VARCHAR(40) NOT NULL
)"""

SYNC_COLUMNS = (
    "bundle",
    "desired_revision",
    "desired_request",
    "applied_request",
    "apply_error",
    "applied_at",
    "synced_revision",
    "branch_revision",
    "last_sync_at",
    "last_error",
    "last_error_at",
)

_REVISION = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
_CREDENTIALS = re.compile(r"(://)[^/@\s]+@")
MAX_ERROR = 2000


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def valid_revision(rev: str | None) -> bool:
    return bool(rev) and bool(_REVISION.match(rev))


def redact(message: str, secrets: tuple[str, ...] = ()) -> str:
    """URL credentials and known secret values removed; bounded."""
    out = _CREDENTIALS.sub(r"\1***@", message or "")
    for s in secrets:
        if s and len(s) >= 4:
            out = out.replace(s, "***")
    return out[:MAX_ERROR]


_ensured = False


def ensure(engine) -> None:
    """Creates the tables once per process, in their own committed transaction."""
    global _ensured
    if _ensured:
        return
    with engine.begin() as conn:
        # concurrent CREATE TABLE IF NOT EXISTS races on Postgres; serialize it (released at commit)
        if engine.dialect.name == "postgresql":
            conn.execute(text("SELECT pg_advisory_xact_lock(7363727561)"))
        conn.execute(text(SYNC_DDL))
        conn.execute(text(REQUEST_DDL))
    _ensured = True


def _ensure_row(conn, bundle: str) -> None:
    conn.execute(
        text("INSERT INTO tangram_dag_sync (bundle) VALUES (:b) ON CONFLICT (bundle) DO NOTHING"), {"b": bundle}
    )


def read(conn, bundle: str) -> dict | None:
    row = conn.execute(
        text(f"SELECT {', '.join(SYNC_COLUMNS)} FROM tangram_dag_sync WHERE bundle = :b"), {"b": bundle}
    ).first()
    return dict(zip(SYNC_COLUMNS, row)) if row else None


def update(conn, bundle: str, **values) -> None:
    unknown = set(values) - set(SYNC_COLUMNS[1:])
    if unknown:
        raise ValueError(f"unknown columns {sorted(unknown)}")
    _ensure_row(conn, bundle)
    sets = ", ".join(f"{k} = :{k}" for k in values)
    conn.execute(text(f"UPDATE tangram_dag_sync SET {sets} WHERE bundle = :bundle"), {**values, "bundle": bundle})


class KeyReused(Exception):
    """The idempotency key was used for another request."""


def request(conn, bundle: str, key: str, action: str, revision: str | None, dag_id: str) -> dict:
    """Records a pin / unpin and makes it the desired state; the same key returns the first request unchanged."""
    existing = request_by_key(conn, key)
    if existing:
        if (existing["action"], existing["revision"], existing["dag_id"], existing["bundle"]) != (
            action,
            revision,
            dag_id,
            bundle,
        ):
            raise KeyReused(key)
        return existing
    req = {
        "idempotency_key": key,
        "request_id": "pin_" + uuid.uuid4().hex,
        "bundle": bundle,
        "action": action,
        "revision": revision,
        "dag_id": dag_id,
        "requested_at": now(),
    }
    inserted = conn.execute(
        text(
            """INSERT INTO tangram_dag_pin_request
                 (idempotency_key, request_id, bundle, action, revision, dag_id, requested_at)
               VALUES (:idempotency_key, :request_id, :bundle, :action, :revision, :dag_id, :requested_at)
               ON CONFLICT (idempotency_key) DO NOTHING"""
        ),
        req,
    ).rowcount
    if not inserted:
        # a concurrent request with the same key won
        return request(conn, bundle, key, action, revision, dag_id)
    update(conn, bundle, desired_revision=revision, desired_request=req["request_id"])
    return req


_REQUEST_COLUMNS = ("idempotency_key", "request_id", "bundle", "action", "revision", "dag_id", "requested_at")


def request_by_key(conn, key: str) -> dict | None:
    row = conn.execute(
        text(f"SELECT {', '.join(_REQUEST_COLUMNS)} FROM tangram_dag_pin_request WHERE idempotency_key = :k"),
        {"k": key},
    ).first()
    return dict(zip(_REQUEST_COLUMNS, row)) if row else None


def request_by_id(conn, request_id: str) -> dict | None:
    row = conn.execute(
        text(f"SELECT {', '.join(_REQUEST_COLUMNS)} FROM tangram_dag_pin_request WHERE request_id = :r"),
        {"r": request_id},
    ).first()
    return dict(zip(_REQUEST_COLUMNS, row)) if row else None


def request_state(req: dict, sync: dict | None) -> tuple[str, str | None]:
    """pending | applied | failed | superseded, and the apply error."""
    if not sync or sync["desired_request"] != req["request_id"]:
        return "superseded", None
    if sync["applied_request"] != req["request_id"]:
        return "pending", None
    if sync["apply_error"]:
        return "failed", sync["apply_error"]
    return "applied", None
