# Airflow on Tangram OS

## Configure DAGs Git Repo Sync:

1.  Prepare a Git repository containing your DAGs.
2.  Create a secret for Git authentication

DAGs are loaded as an Airflow **git DAG bundle** (`tangram-dags`): the DAG processor fetches the branch every
minute, every DAG run records the commit it was created with, and its tasks execute exactly that commit.

## AI SRE deploys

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

## Generate Secrets

### 1. Fernet Key

Airflow uses a Fernet key to encrypt sensitive information (e.g., connection passwords).

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

> [!CAUTION]
> Once connection credentials and variables have been encrypted using a fernet key, changing the key will cause decryption of existing credentials to fail. 


### 2. API Secret Key

It is used to authenticate internal API clients to core

```bash
openssl rand -hex 32
```

## Logging

When deploying this Airflow App on Tangram OS, a storage bucket will be provisioned for storing task instance logs.
