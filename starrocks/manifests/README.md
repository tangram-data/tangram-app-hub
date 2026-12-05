# StarRocks

Run a StarRocks SQL engine in your Tangram workspace for analytical queries and
continuous Kafka ingestion. The app manages one cluster per workspace deployment,
named `starrocks`, with storage provisioned automatically.

## Run your first query

1. Install StarRocks from App Hub and open **Initialize cluster**.
2. Choose frontend and compute sizing. **Frontends (FE)** hold metadata and plan
   queries; **compute nodes (CN)** execute them. Choose fixed compute capacity or
   autoscaling, and optionally enable auto-stop.
3. Wait for **Active**. The app registers the cluster as a SQL engine.
4. Select it in a Tangram SQL notebook and run:

   ```sql
   SELECT 1 AS connected;
   ```

   You should get one row containing `1`.
5. To query Iceberg or Delta tables, install the relevant catalog app, grant data
   access to the engine's service account, and select an existing table:

   ```sql
   SELECT * FROM iceberg.sales.orders LIMIT 10;
   -- Or read delta.sales.orders.
   ```

Use your own database and table names. The submitting user also needs Tangram
permissions for the engine and datasets. PostgreSQL clients connect through the
Tangram SQL proxy; the cluster's native endpoints are internal.

## Ingest from Kafka

Open **Ingestion** to create a routine load: a continuous job that reads a Kafka
topic into an existing StarRocks table. Choose the target table, source topic,
starting offset and JSON/CSV field mapping; preview the SQL before creating it.

- **Tangram Kafka:** the app creates a dedicated service account for the job and
  grants topic access. The creator needs permission to assign the topic's roles.
- **External Kafka:** supply brokers, topic and any required client properties.

Check loaded/error row counts and consumer lag to verify progress. **Pause / Resume**
keeps the job; **Stop** permanently removes it.

## Manage compute

| Action | What happens |
|---|---|
| Auto-stop after idleness | Compute stops; frontends stay up. A data query wakes compute again. Active routine loads prevent idle suspension. |
| Stop | Frontends and compute stop. Queries do not restart a manually stopped cluster. |
| Start | Brings the cluster back. |
| Scale | Changes compute capacity; manual scaling is unavailable while autoscaling owns the replica count. |
| Delete | Removes the cluster, its persistent volumes and SQL engine registration. |

Inspect **Instances** for pod status and logs. A failed creation or degraded cluster
shows a status message to help identify the cause.

See the [operations guide](#cluster) for lifecycle states, sizing,
autoscaling, endpoints and Kafka ingestion requirements.

## Cluster

### Lifecycle

Creating the cluster is asynchronous. After you request initialization, the cluster moves through
these states:

| Status | Meaning |
|---|---|
| `Creating` | Request accepted, work is starting |
| `InstallingOperator` | Waiting for the StarRocks operator to be ready |
| `DeployingStarRocks` | StarRocks FE/CN components are rolling out |
| `Active` | Ready — SQL engine registered, endpoints available |
| `Degraded` | A component reports failure; check the status message |
| `Suspended` | Compute scaled to zero — after the idle timeout (resumes on the next SQL query) or by a user's Stop (stays stopped until started) |
| `Resuming` | Compute scaling back up after a suspend; flips to `Active` once nodes are ready |
| `CreationFailed` | Creation failed — see the status message |
| `Deleting` / `DeletionFailed` | Asynchronous deletion in progress / failed |

### What you can do

- **Initialize the cluster** — FE replicas (1 or 3) and sizing, compute sizing with either a fixed
  replica count or autoscaling, and an optional auto-stop (idle) timeout.
- **Get the cluster** — including lifecycle status and status messages.
- **Update resources** — change FE/compute sizing, autoscaling, and the auto-stop timeout of an
  Active cluster; the operator rolls the change out.
- **Stop / Start** — stop releases compute and the FE until someone starts the cluster
  again; SQL queries do not wake a cluster a user stopped. Start brings the FE and compute back (also for an
  idle-stopped cluster).
- **Scale compute** — change the CN replica count of an Active cluster. Rejected while autoscaling
  is enabled (the autoscaler owns the count — adjust the min/max range instead).
- **Get endpoints** — the FE MySQL endpoint (port 9030), FE HTTP endpoint (port 8030), and the
  registered SQL engine name for use with the SQL proxy. The FE stays cluster-internal; queries go
  through the SQL proxy.
- **Inspect instances** — status and log tails of the cluster's FE/CN pods for debugging.
- **Delete the cluster** — removes the StarRocks cluster, its persistent volumes, and the SQL
  engine registration.

### Compute autoscaling

Enable autoscaling to let a Kubernetes HPA drive the CN replica count between a min/max range based
on CPU utilization (configurable target). Scale-to-zero via autoscaling is not supported — the
minimum is 1 instance. New CN nodes start with a cold data cache, so expect briefly slower queries
right after a scale-out.

### Auto-stop when idle

With an idle timeout configured, the app watches query activity (and active routine loads) and
scales compute to zero after the timeout (status `Suspended`). The FE stays up, so the catalog
remains browsable and metadata queries keep working — only data-scanning compute is released. The
next SQL query wakes the cluster automatically: the session opens at once and its first statement
waits while compute comes back (typically 1–3 minutes, within the query's timeout), then queries
run normally. A cluster stopped with **Stop** is not woken by queries; they fail with a message to
start it.

## Querying

The Active cluster is registered as a SQL engine. Connect through the Tangram SQL proxy with any
PostgreSQL client and select the engine to run SQL against StarRocks.

## Kafka ingestion (routine loads)

The Ingestion tab creates and manages StarRocks routine load jobs — continuous ingestion from a
Kafka topic into a table — without writing SQL. A form describes the job (target database/table,
source, start offset, JSON/CSV mapping, optional row filter); the app renders the
`CREATE ROUTINE LOAD` statement (previewable) and executes it on the cluster FE. Each created job
is registered as a `RoutineLoad` resource in the workspace resource registry.

Two source kinds are supported:

- **Tangram Kafka** — pick a topic of the workspace's Tangram-managed Kafka (the
  `ai.tangram/kafka-operator` app). The app provisions a dedicated service account for the job,
  grants it the topic's `reader` role, and configures the consumer against the cluster's
  IAM-authorized token listener (SASL/OAUTHBEARER via the kafka app's OAuth token endpoint).
  Requires the kafka-operator token lane to be enabled; stopping the job deletes the service
  account. The creator needs permission to assign the topic's roles — when they lack it, creation
  fails with the service-account name so a workspace admin can bind the topic's `reader` role to
  that account; retrying afterwards reuses the account and proceeds.
- **External Kafka** — explicit broker list, topic and optional Kafka client properties
  (e.g. SASL credentials), passed through to the consumer.

The job list shows live state (`RUNNING`, `PAUSED`, `UNSTABLE`, ...), loaded/error row counters,
and per-partition consumed offsets with lag against the newest source offsets. Jobs can be paused
and resumed in place; stopping a job is permanent and removes its registry entry.
