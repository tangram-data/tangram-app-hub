"""Git DAG bundle with a pinnable revision and a recorded sync status.

The DAG processor tracks the branch, or the pinned commit while a pin is the desired state. Every DAG run records the
bundle version (commit) it was created with and workers check out exactly that commit (Airflow bundle versioning), so
a run's revision is what it executed. Each refresh records the checked-out revision, the branch tip and any error in
`tangram_dag_sync`. Workers (a fixed version) behave as the stock bundle and never touch the database.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager, nullcontext
from urllib.parse import quote

from airflow.providers.git.bundles.git import GitDagBundle

from tangram_airflow import state

log = logging.getLogger(__name__)


class TangramGitDagBundle(GitDagBundle):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._secrets: tuple[str, ...] = ()
        self._with_credentials()

    # login:password in https URLs (the stock hook sends the password alone)
    def _with_credentials(self) -> None:
        if not self.hook or not self.git_conn_id:
            return
        try:
            conn = self.hook.get_connection(self.git_conn_id)
        except Exception:  # noqa: BLE001 - the stock URL stays
            return
        host, login, password = conn.host or "", conn.login or "", conn.password or ""
        self._secrets = tuple(s for s in (password, quote(password, safe="")) if s)
        _mask(self._secrets)
        if password and host.startswith("https://") and "@" not in host.split("/")[2]:
            user = quote(login, safe="") + ":" if login else ""
            self.repo_url = host.replace("https://", f"https://{user}{quote(password, safe='')}@", 1)

    def initialize(self) -> None:
        try:
            super().initialize()
        except Exception as e:
            raise self._failed(e, record=not self.version) from None

    def refresh(self) -> None:
        if self.version:
            return super().refresh()
        try:
            with self.lock():
                self._refresh_to_desired()
        except Exception as e:
            raise self._failed(e, record=True) from None

    # pruned, so a branch deleted at the remote is not served from a stale ref
    def _fetch_bare_repo(self):
        refspecs = ["+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*"]
        cm = nullcontext()
        if self.hook and (cmd := self.hook.env.get("GIT_SSH_COMMAND")):
            cm = self.bare_repo.git.custom_environment(GIT_SSH_COMMAND=cmd)
        with cm:
            self.bare_repo.remotes.origin.fetch(refspecs, prune=True)

    def _refresh_to_desired(self) -> None:
        cm = self.hook.configure_hook_env() if self.hook else nullcontext()
        with cm:
            self._fetch_bare_repo()
            self.repo.remotes.origin.fetch(
                ["+refs/heads/*:refs/remotes/origin/*", "+refs/tags/*:refs/tags/*"], prune=True
            )
        remote_branch = f"origin/{self.tracking_ref}"
        if remote_branch in [r.name for r in self.repo.remotes.origin.refs]:
            target = remote_branch
        elif self.tracking_ref in [t.name for t in self.repo.tags]:
            target = self.tracking_ref
        else:
            raise ValueError(f"{self.tracking_ref} is not a branch or tag of the remote")
        branch_sha = self.repo.commit(target).hexsha
        # an unreadable desired state fails the refresh: tracking now could undo a rollback
        with _db() as conn:
            desired = state.read(conn, self.name) or {}
        pin, request_id = desired.get("desired_revision"), desired.get("desired_request")
        apply_error = None
        if pin:
            apply_error = self._pin_error(pin, branch_sha)
            if apply_error is None:
                self.repo.head.reset(pin, index=True, working_tree=True)
            else:
                # stay on the last checkout (it survives restarts): a refused pin never undoes an earlier rollback
                last = desired.get("synced_revision")
                if last and last != self.repo.head.commit.hexsha:
                    if not self._has_version(self.repo, last):
                        # nothing safe to serve: fail without recording a new checkout
                        raise ValueError(f"pin {pin} refused ({apply_error}) and the last checkout {last} is gone")
                    self.repo.head.reset(last, index=True, working_tree=True)
                log.warning("DAG bundle %s: pin %s not applied: %s", self.name, pin, apply_error)
        else:
            self.repo.head.reset(target, index=True, working_tree=True)
        stamp = state.now()
        with _db() as conn:
            current = state.read(conn, self.name) or {}
            values = dict(
                synced_revision=self.repo.head.commit.hexsha,
                branch_revision=branch_sha,
                last_sync_at=stamp,
                last_error=None,
                last_error_at=None,
            )
            # a request that arrived during this refresh is applied by the next one
            if current.get("desired_request") == request_id and current.get("applied_request") != request_id:
                values.update(applied_request=request_id, apply_error=apply_error, applied_at=stamp)
            elif current.get("applied_request") == request_id:
                values.update(apply_error=apply_error)
            state.update(conn, self.name, **values)

    # only commits of the tracked branch's history: reviewed code, never an arbitrary ref
    def _pin_error(self, pin: str, branch_sha: str) -> str | None:
        if not state.valid_revision(pin):
            return f"{pin} is not a full commit SHA"
        if not self._has_version(self.repo, pin):
            return f"commit {pin} is not in the repository"
        if not self.repo.is_ancestor(pin, branch_sha):
            return f"commit {pin} is not on the history of {self.tracking_ref}"
        return None

    # the error, credentials removed, recorded and re-raised without the original chain (it holds the URL)
    def _failed(self, e: Exception, record: bool) -> Exception:
        from airflow.exceptions import AirflowException

        msg = state.redact(f"{type(e).__name__}: {e}", self._secrets)
        if e.__cause__:
            msg = state.redact(f"{msg} (caused by {type(e.__cause__).__name__}: {e.__cause__})", self._secrets)
        if record:
            try:
                with _db() as conn:
                    state.update(conn, self.name, last_error=msg, last_error_at=state.now())
            except Exception:  # noqa: BLE001
                log.warning("DAG bundle %s: could not record the sync error", self.name)
        return AirflowException(f"DAG bundle {self.name}: {msg}")


def _mask(secrets) -> None:
    try:
        from airflow.sdk.execution_time.secrets_masker import mask_secret
    except ImportError:  # pragma: no cover - older layout
        from airflow.utils.log.secrets_masker import mask_secret
    for s in secrets:
        mask_secret(s)


@contextmanager
def _db():
    from airflow.settings import engine

    state.ensure(engine)
    with engine.begin() as conn:
        yield conn
