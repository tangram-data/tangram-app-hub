"""AI SRE deploy API for Airflow (served by the api-server as a plugin app under /tangram).

The DAG repository's revision is the deployable unit: the DAG processor tracks the branch or a pinned commit of its
history; every run records the commit it was created with and executes. `{app}` is the DAG id (the workload). Pins
apply to the whole repository (every DAG of the bundle); the DAG processor applies them within seconds.
"""

from __future__ import annotations

import hashlib
from datetime import datetime

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from tangram_airflow import run_facts, state

api = FastAPI(title="Tangram Airflow deploy API", docs_url=None, redoc_url=None, openapi_url=None)
PREFIX = "/deploy/v1/dags/{app}"
BUNDLE_CLASS = "TangramGitDagBundle"


class PinBody(BaseModel):
    revision: str
    idempotencyKey: str = Field(min_length=1, max_length=200)


class UnpinBody(BaseModel):
    idempotencyKey: str = Field(min_length=1, max_length=200)


class TriggerBody(BaseModel):
    idempotencyKey: str = Field(min_length=1, max_length=200)
    expectedRevision: str | None = None
    conf: dict | None = None


def err(code: int, error_code: str, message: str, detail: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=code, content={"errorCode": error_code, "message": message, "detail": detail})


def bundle_conf() -> dict | None:
    from airflow.configuration import conf
    from airflow.hooks.base import BaseHook

    for b in conf.getjson("dag_processor", "dag_bundle_config_list", fallback=[]) or []:
        if str(b.get("classpath", "")).endswith(BUNDLE_CLASS):
            kw = b.get("kwargs") or {}
            repo = kw.get("repo_url")
            if not repo and kw.get("git_conn_id"):
                try:
                    repo = BaseHook.get_connection(kw["git_conn_id"]).host
                except Exception:  # noqa: BLE001
                    repo = None
            return {
                "name": b["name"],
                "repo": state.redact(repo) if repo else None,
                "branch": kw.get("tracking_ref"),
                "path": kw.get("subdir") or None,
            }
    return None


def _session():
    from airflow.utils.session import create_session

    return create_session()


def _dag(session, dag_id: str):
    from airflow.models.dag import DagModel

    return session.get(DagModel, dag_id)


def _pin_view(req: dict, sync: dict | None) -> dict:
    st, error = state.request_state(req, sync)
    return {
        "requestId": req["request_id"],
        "action": req["action"],
        "revision": req["revision"],
        "dagId": req["dag_id"],
        "requestedAt": req["requested_at"],
        "state": st,
        "error": error,
    }


@api.get(PREFIX + "/current")
def current(app: str):
    from sqlalchemy import select

    from airflow.models.dag import DagModel
    from airflow.models.dagbundle import DagBundleModel
    from airflow.models.dagrun import DagRun
    from airflow.models.errors import ParseImportError

    bundle = bundle_conf()
    if bundle is None:
        return err(503, "NotConfigured", "no Tangram DAG bundle is configured")
    with _session() as s:
        dm = _dag(s, app)
        if dm is None:
            return err(404, "NotFound", f"DAG {app} not found")
        state.ensure(s.get_bind())
        sync = state.read(s, bundle["name"]) or {}
        model = s.get(DagBundleModel, bundle["name"])
        req = state.request_by_id(s, sync["desired_request"]) if sync.get("desired_request") else None
        files = [f for f in (dm.relative_fileloc, dm.fileloc) if f]
        ie = s.scalar(
            select(ParseImportError)
            .where(ParseImportError.bundle_name == dm.bundle_name, ParseImportError.filename.in_(files))
            .limit(1)
        )
        repo_dags = list(
            s.scalars(
                select(DagModel.dag_id)
                .where(DagModel.bundle_name == dm.bundle_name, ~DagModel.is_stale)
                .order_by(DagModel.dag_id)
                .limit(1000)
            )
        )
        active = s.scalar(
            select(DagRun.run_id)
            .where(DagRun.dag_id == app, DagRun.state.in_(("queued", "running")))
            .order_by(DagRun.id.desc())
            .limit(1)
        )
        return {
            "workload": app,
            "bundle": bundle["name"],
            "source": {"repo": bundle["repo"], "branch": bundle["branch"], "path": bundle["path"]},
            "mode": "pinned" if sync.get("desired_revision") else "tracking",
            "syncedRevision": sync.get("synced_revision") or (model.version if model else None),
            "branchRevision": sync.get("branch_revision"),
            "lastSyncAt": sync.get("last_sync_at"),
            "lastSyncError": (
                {"message": sync["last_error"], "at": sync.get("last_error_at")} if sync.get("last_error") else None
            ),
            "pin": _pin_view(req, sync) if req else None,
            "dag": {
                "dagId": dm.dag_id,
                "loadedRevision": dm.bundle_version,
                "fileloc": dm.relative_fileloc,
                "lastParsedAt": run_facts.iso(dm.last_parsed_time),
                "isPaused": bool(dm.is_paused),
                "isStale": bool(dm.is_stale),
                "importError": (
                    {"message": (ie.stacktrace or "")[-run_facts.MAX_FAILURE :], "at": run_facts.iso(ie.timestamp)}
                    if ie
                    else None
                ),
            },
            # a pin moves all of these
            "repositoryDags": repo_dags,
            "activeRunId": active,
        }


@api.get(PREFIX + "/runs/{runId}/facts")
def facts(app: str, runId: str):
    from sqlalchemy import select

    from airflow.models.dagrun import DagRun

    with _session() as s:
        dr = s.scalar(select(DagRun).where(DagRun.dag_id == app, DagRun.run_id == runId))
        if dr is None:
            return err(404, "NotFound", f"run {runId} of DAG {app} not found")
        return run_facts.facts(s, dr, bundle_conf() or {})


@api.get(PREFIX + "/runs")
def runs(
    app: str,
    since: datetime | None = None,
    revision: str | None = None,
    cursor: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
):
    from sqlalchemy import select

    from airflow.models.dagrun import DagRun

    q = select(DagRun).where(DagRun.dag_id == app)
    if since:
        q = q.where(DagRun.run_after >= since)
    if revision:
        q = q.where(DagRun.bundle_version == revision)
    if cursor:
        if not cursor.isdigit():
            return err(400, "InvalidCursor", "cursor is not one this API returned")
        q = q.where(DagRun.id > int(cursor))
    with _session() as s:
        rows = list(s.scalars(q.order_by(DagRun.id).limit(limit + 1)))
        page = rows[:limit]
        return {
            "runs": [run_facts.entry(r) for r in page],
            "nextCursor": str(page[-1].id) if len(rows) > limit else None,
        }


@api.get(PREFIX + "/last-good")
def last_good(app: str, before: datetime):
    from sqlalchemy import select

    from airflow.models.dagrun import DagRun

    with _session() as s:
        dr = s.scalar(
            select(DagRun)
            .where(DagRun.dag_id == app, DagRun.state == "success", DagRun.end_date < before)
            .order_by(DagRun.end_date.desc())
            .limit(1)
        )
        if dr is None:
            return err(404, "NotFound", f"DAG {app} has no succeeded run before {before.isoformat()}")
        return run_facts.facts(s, dr, bundle_conf() or {})


def _request(app: str, key: str, action: str, revision: str | None):
    from sqlalchemy import update

    from airflow.models.dagbundle import DagBundleModel

    bundle = bundle_conf()
    if bundle is None:
        return err(503, "NotConfigured", "no Tangram DAG bundle is configured")
    with _session() as s:
        dm = _dag(s, app)
        if dm is None:
            return err(404, "NotFound", f"DAG {app} not found")
        if dm.bundle_name != bundle["name"]:
            return err(409, "OtherBundle", f"DAG {app} is not synced from the Tangram DAG repository")
        state.ensure(s.get_bind())
        try:
            req = state.request(s, bundle["name"], key, action, revision, app)
        except state.KeyReused:
            return err(409, "IdempotencyKeyReused", "the idempotency key was used for another request")
        # the DAG processor refreshes a bundle whose last refresh is unknown at its next check (seconds)
        s.execute(update(DagBundleModel).where(DagBundleModel.name == bundle["name"]).values(last_refreshed=None))
        s.flush()
        return {"bundle": bundle["name"], **_pin_view(req, state.read(s, bundle["name"]))}


@api.post(PREFIX + "/pin")
def pin(app: str, body: PinBody):
    rev = body.revision.strip().lower()
    if not state.valid_revision(rev):
        return err(400, "InvalidRevision", "revision must be a full commit SHA")
    return _request(app, body.idempotencyKey, "pin", rev)


@api.post(PREFIX + "/unpin")
def unpin(app: str, body: UnpinBody):
    return _request(app, body.idempotencyKey, "unpin", None)


def run_id_for(key: str) -> str:
    return "tangram__" + hashlib.sha256(key.encode()).hexdigest()[:32]


@api.post(PREFIX + "/runs")
def trigger(app: str, body: TriggerBody):
    from sqlalchemy import select
    from sqlalchemy.exc import IntegrityError

    from airflow.models.dag import DagModel
    from airflow.models.dagbag import DagBag
    from airflow.models.dagrun import DagRun
    from airflow.utils import timezone
    from airflow.utils.state import DagRunState
    from airflow.utils.types import DagRunTriggeredByType, DagRunType

    rid = run_id_for(body.idempotencyKey)

    def existing(s):
        dr = s.scalar(select(DagRun).where(DagRun.dag_id == app, DagRun.run_id == rid))
        return {"runId": dr.run_id, "revision": dr.bundle_version, "created": False} if dr else None

    expected = (body.expectedRevision or "").strip().lower() or None
    try:
        with _session() as s:
            if found := existing(s):
                return found
            # the DAG row stays locked until commit: the DAG processor cannot move its revision meanwhile
            dm = s.scalar(select(DagModel).where(DagModel.dag_id == app).with_for_update())
            if dm is None or dm.is_stale:
                return err(404, "NotFound", f"DAG {app} not found")
            if dm.has_import_errors:
                return err(409, "DagImportError", f"DAG {app} has import errors")
            if dm.is_paused:
                return err(409, "DagPaused", f"DAG {app} is paused")
            if expected and dm.bundle_version != expected:
                raise _Mismatch(dm.bundle_version)
            dag = DagBag(read_dags_from_db=True).get_dag(app, session=s)
            if dag is None:
                return err(404, "NotFound", f"DAG {app} is not serialized yet")
            dr = dag.create_dagrun(
                run_id=rid,
                logical_date=None,
                data_interval=None,
                run_after=timezone.utcnow(),
                conf=body.conf or {},
                run_type=DagRunType.MANUAL,
                triggered_by=DagRunTriggeredByType.REST_API,
                state=DagRunState.QUEUED,
                session=s,
            )
            s.flush()
            # rolled back unless the run carries the expected commit
            if expected and dr.bundle_version != expected:
                raise _Mismatch(dr.bundle_version)
            return {"runId": dr.run_id, "revision": dr.bundle_version, "created": True}
    except _Mismatch as m:
        return err(
            409,
            "RevisionMismatch",
            f"DAG {app} is loaded at {m.loaded}, not {expected}",
            {"expected": expected, "loaded": m.loaded},
        )
    except IntegrityError:
        # a concurrent request with the same key created it
        with _session() as s:
            if found := existing(s):
                return found
        raise


class _Mismatch(Exception):
    def __init__(self, loaded):
        super().__init__(loaded)
        self.loaded = loaded


class RootPathTolerant:
    """Mounted under the api-server's base path, reached with or without it: route on the part of the root path the
    request path starts with (Starlette sets the mount's root path to base path + mount prefix)."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            root, path = scope.get("root_path", ""), scope.get("path", "")
            if root and not path.startswith(root):
                cuts = [i for i, c in enumerate(root) if c == "/" and path.startswith(root[i:])]
                if cuts:
                    scope = {**scope, "root_path": root[cuts[0] :]}
        await self.inner(scope, receive, send)


app = RootPathTolerant(api)
