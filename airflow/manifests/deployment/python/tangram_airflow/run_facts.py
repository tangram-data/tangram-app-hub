"""DAG run records for the deploy API: status, the revision the run was created with and executed, failure text."""

from __future__ import annotations

import logging
from datetime import datetime

log = logging.getLogger(__name__)

STATUS = {"queued": "Queued", "running": "Running", "success": "Succeeded", "failed": "Failed"}
MAX_FAILURE = 8000
FAILED_TASK_STATES = ("failed", "upstream_failed")


def iso(v: datetime | None) -> str | None:
    return v.isoformat().replace("+00:00", "Z") if v else None


def status(raw: str | None) -> str:
    return STATUS.get(raw or "", (raw or "unknown").capitalize())


def source(bundle: dict, revision: str | None) -> dict:
    return {
        "repo": bundle.get("repo"),
        "branch": bundle.get("branch"),
        "path": bundle.get("path") or None,
        "commit": revision,
        # the bundle version Airflow recorded on the run; workers check out exactly this commit
        "trust": "bundle_version" if revision else "unknown",
    }


def entry(dr) -> dict:
    return {
        "runId": dr.run_id,
        "status": status(dr.state),
        "revision": dr.bundle_version,
        "runType": str(getattr(dr.run_type, "value", dr.run_type)),
        "submittedAt": iso(dr.queued_at or dr.run_after),
        "startedAt": iso(dr.start_date),
        "endedAt": iso(dr.end_date),
    }


def facts(session, dr, bundle: dict) -> dict:
    from airflow.models.dag_version import DagVersion

    version = session.get(DagVersion, dr.created_dag_version_id) if dr.created_dag_version_id else None
    tasks = failed_tasks(session, dr)
    failure = None
    if dr.state == "failed":
        failure = failure_text(session, dr, tasks)
    return {
        **entry(dr),
        "dagId": dr.dag_id,
        "state": dr.state,
        "bundle": bundle.get("name"),
        "dagVersion": version.version_number if version else None,
        "triggeredBy": str(getattr(dr.triggered_by, "value", dr.triggered_by)) if dr.triggered_by else None,
        "source": source(bundle, dr.bundle_version),
        "failedTasks": [
            {"taskId": t.task_id, "mapIndex": t.map_index, "tryNumber": t.try_number, "state": t.state} for t in tasks
        ],
        "failure": failure,
    }


def failed_tasks(session, dr) -> list:
    from sqlalchemy import select

    from airflow.models.taskinstance import TaskInstance

    q = (
        select(TaskInstance)
        .where(
            TaskInstance.dag_id == dr.dag_id,
            TaskInstance.run_id == dr.run_id,
            TaskInstance.state.in_(FAILED_TASK_STATES),
        )
        .order_by(TaskInstance.end_date.desc().nullslast(), TaskInstance.task_id)
        .limit(20)
    )
    return list(session.scalars(q))


def failure_text(session, dr, tasks: list) -> str:
    """The first failed task's error (traceback from its log), else a summary."""
    names = ", ".join(t.task_id for t in tasks)
    head = f"DAG {dr.dag_id} run {dr.run_id} failed." + (f" Failed tasks: {names}." if names else "")
    first = next((t for t in tasks if t.state == "failed"), None)
    if first is None:
        return head
    try:
        text = task_error(first)
    except Exception as e:  # noqa: BLE001 - logs are best effort
        log.warning("could not read the log of %s: %s", first.task_id, e)
        text = f"(log unavailable: {type(e).__name__})"
    body = f"{head}\nTask {first.task_id} (try {first.try_number}):\n{text}"
    return body[-MAX_FAILURE:]


def task_error(ti) -> str:
    from airflow.utils.log.log_reader import TaskLogReader

    logs, _ = TaskLogReader().read_log_chunks(ti, ti.try_number, {"download_logs": True})
    messages = logs if isinstance(logs, list) else [logs]
    return error_from_messages(messages)


def error_from_messages(messages: list) -> str:
    """Structured exceptions (`error_detail`) as a traceback, else the lines from the last 'Traceback', else the tail."""
    lines = []
    for m in messages:
        d = m if isinstance(m, dict) else getattr(m, "model_dump", lambda: {"event": str(m)})()
        detail = d.get("error_detail")
        if detail:
            return format_error_detail(detail)
        lines.append(str(d.get("event", "")))
    text = "\n".join(lines)
    at = text.rfind("Traceback (most recent call last)")
    return text[at:] if at >= 0 else text[-2000:]


def format_error_detail(detail: list) -> str:
    out = []
    for exc in detail if isinstance(detail, list) else [detail]:
        out.append("Traceback (most recent call last):")
        for f in exc.get("frames", []):
            out.append(f'  File "{f.get("filename")}", line {f.get("lineno")}, in {f.get("name")}')
        out.append(f"{exc.get('exc_type')}: {exc.get('exc_value')}")
    return "\n".join(out)
