# Airflow on Tangram

Run Airflow DAGs from a Git repository in your Tangram workspace. The app loads your
DAG files, runs scheduled or manually triggered workflows, and stores task logs in
an app-provisioned storage bucket.

## Before you start

Prepare a Git repository containing your DAGs and credentials that can read it.
You also need two keys for Airflow; generate them before installing the app.

## 1. Generate the Airflow keys

Generate a Fernet key in a Python environment with `cryptography` installed:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Airflow uses this key to encrypt connection passwords and other sensitive values.
Keep it: replacing it after credentials have been encrypted prevents Airflow from
reading those credentials unless you perform a proper key rotation.

Generate a separate internal API secret:

```bash
openssl rand -hex 32
```

## 2. Install and configure

Install Airflow from App Hub and enter these settings:

| Setting | What to enter |
|---|---|
| `dagsGitRepo` | Git repository URL, such as `https://github.com/my-org/my-dags`. |
| `dagsGitRepoBranch` | Branch to track, such as `main`. |
| `dagsGitRepoSubPath` | Folder containing DAGs, such as `dags`; leave empty if DAGs are at the repository root. |

Enter the four install secrets:

| Secret | What to enter |
|---|---|
| `gitUser` | Git username. |
| `gitPassword` | Git password or PAT with read access to the repository. |
| `fernetKey` | Fernet key generated above. |
| `apiSecretKey` | Internal API secret generated above. |

The optional `airflowDockerImageRepo` and `airflowDockerImageTag` settings select the
Airflow image. Keep the defaults unless you need a custom image, for example to
include dependencies your DAGs import.

## 3. Run your first DAG

1. Open the installed app and wait for your DAG to appear.
2. Check for import errors. If one appears, check the repository path and the DAG's
   Python dependencies.
3. Enable the DAG for scheduling, or trigger a manual run.
4. Open the run, select a task and inspect its logs. A successful test run should
   finish with successful task states.

## How Git updates work

The DAG processor checks the tracked branch every minute. Each DAG run records its
Git commit, and its tasks execute that same commit, so an update does not change
code halfway through a run.

AI SRE can pin or roll back a repository revision. A pin affects **every DAG in
that repository**. See the [deployment API reference](#ai-sre-deployment-api) for
permissions and request details.

## If DAGs do not appear

Check the repository URL, branch, sub-path and Git credentials first. Then check
Airflow's DAG import errors for missing packages or invalid Python. Task execution
failures are shown in the run's task logs; a DAG import failure happens before a
run can start.

## AI SRE deployment API

The app serves an Airflow flavour of `ai-sre-deploy` at `/tangram/deploy/v1/dags/{app}/...` (`app` = DAG id), so
AI SRE can prove a merged DAG fix in production and roll it back:

| Operation id | Request | Action |
|---|---|---|
| `deployCurrent` | `GET current` | `DAG.Get` |
| `deployRunFacts` | `GET runs/{runId}/facts` | `DAG.Get` |
| `deployRuns` | `GET runs?since=&revision=&cursor=&limit=` | `DAG.Get` |
| `deployLastGood` | `GET last-good?before=` | `DAG.Get` |
| `deployPin` | `POST pin {revision, idempotencyKey}` | `DagRepository.PinRevision` (workspace Admin) |
| `deployUnpin` | `POST unpin {idempotencyKey}` | `DagRepository.PinRevision` (workspace Admin) |
| `deployTriggerRun` | `POST runs {idempotencyKey, expectedRevision?, conf?}` | `DAG.Run` |

- The deployable unit is the repository revision. A pin applies to **every DAG** of the repository, so it is
  authorized workspace-wide on `DagRepository` (`current` lists the affected DAGs in `repositoryDags`, for
  information); only commits on the tracked branch's history can be pinned. The DAG processor applies a pin or unpin within seconds
  (`pending` → `applied` | `failed`); a failed pin leaves the checkout where it was.
- `current` reports the synced revision, the branch tip, the last fetch error, the pin, and the DAG's own loaded
  revision and import error (a fix that breaks parsing shows up there, not as a run).
- Pin, unpin and trigger take an `idempotencyKey`: the same key returns the same request or run.
