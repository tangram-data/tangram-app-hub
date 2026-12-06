# Sail

Run SQL queries and Python data jobs over your workspace's Iceberg and Delta Lake
tables. Sail is a Spark-compatible engine written in Rust. Tangram creates the
compute, connects it to your catalogs and makes it available in SQL notebooks,
dashboards and flows.

| You want to… | Use |
|---|---|
| Run interactive SQL | A cluster, selected as a SQL engine. |
| Run a Python script | An application with an uploaded entry file. |
| Process Kafka events continuously | A streaming application. |

Clusters and applications have separate compute and service accounts. You can run
an application without first creating an interactive cluster.

## Run your first SQL query

1. Install Sail from App Hub and open **Clusters → New cluster**.
2. Enter a name and choose driver and worker sizing. The driver plans queries;
   workers execute distributed tasks. With zero workers, work runs in the driver.
3. Wait for **Active**, then select the cluster as the engine in a Tangram SQL notebook.
4. Run a connection check:

   ```sql
   SELECT 1 AS connected;
   ```

   You should get one row containing `1`.
5. To query data, install the Iceberg or Delta app and prepare a table. Grant both
   yourself and the cluster's service account access, then run:

   ```sql
   SELECT * FROM iceberg.sales.orders LIMIT 10;
   -- For a Delta table, use delta.sales.orders instead.
   ```

Replace `sales.orders` with a table you can access. Each cluster is a separate SQL
engine; several can run in one workspace.

To read Snowflake-managed Iceberg tables, install the Snowflake connector (0.1.1 or
later) and see its README. Running clusters pick this up after a restart.

## Give compute access to data

The cluster page shows its service account. Applications have their own accounts.
A workspace admin must grant the relevant account data access as well as granting
access to the person submitting the query.

- **Iceberg:** table `reader` to read; table `writer` to change existing data. Creating tables needs table `owner` on the intended scope.
- **Delta:** database `viewer` plus table `reader` to read, or table `writer` to
  change existing data. Creating tables, changing table metadata and running
  maintenance need table `owner` on the intended scope.
- **Kafka:** cluster `client` and topic `reader` for streaming input; topic `writer`
  for output.

Scope grants to the resources the job needs. A missing-permission error identifies
the account and grant to check.

## Run your first Python job

1. Open **Applications → New application**. Choose a name, set **Main file** to
   `main.py`, leave **Streaming job** off and choose driver sizing and a max duration.
2. Save this script as `main.py`. The app supplies the `spark` session:

   ```python
   spark.sql("SELECT 1 AS connected").show()
   ```

3. On the application's **Files** tab, upload it as a `PyFile` with version `1.0.0`.
4. Choose **Run**, open the run and check its logs for the result. A completed test
   should reach **Succeeded**.
5. Before adding table reads or writes, grant the **application's** service account
   the required data access. Cluster grants do not apply to applications.

Upload changed files as higher versions. Normal runs use the latest version of
each file; an active AI SRE deployment generation pins its own versions and settings.

## Monitor and manage

- Open a run's **Logs** or **Sail UI** to inspect jobs and streaming progress.
- Set optional cluster auto-stop to release idle compute. **Stop** ends cluster
  compute; **Start** brings it back. Cluster sizing changes restart the driver.
- Configure alerts, retries and run-history retention in application run settings.
  Enable retries only for jobs that are safe to run again after a partial write.

## Reference

- [Clusters: sizing, lifecycle, access and auto-stop](#cluster)
- [Applications: files, tokens, runs, notifications and retries](#applications-pyspark-jobs)
- [Streaming: Kafka examples, real-time mode, sinks and checkpoints](#streaming-applications)
- [Monitoring, retention and engine settings](#sail-ui)
- [Catalogs, maintenance and lineage](#catalogs)
- [AI SRE deployment API](#ai-sre-deployment-api)
- [Release notes](#whats-new)

## If something fails

| Symptom | What to check |
|---|---|
| Cluster never becomes Active | Cluster status message and instance logs. |
| Query is denied | Your own access and the cluster service account's grants. |
| Application cannot run | A `PyFile` matching **Main file** must be uploaded. |
| Job fails | Run logs; Python dependencies; worker task slots and sizing. |
| Stream starts from the beginning | Keep its query name and checkpoint location stable. See the streaming guide. |

## Cluster

### Lifecycle

Creating the cluster is asynchronous. After you request initialization, the cluster moves through
these states:

| Status | Meaning |
|---|---|
| `Creating` | Request accepted, work is starting |
| `DeployingSail` | The driver is rolling out |
| `Active` | Ready — SQL engine registered, Flight SQL endpoint available |
| `Degraded` | The driver is not ready; check the status message |
| `Stopped` | Stopped by a user or by auto-stop; nothing runs until it is started again |
| `Starting` | A start was requested; the driver is coming back |
| `CreationFailed` | Creation failed — see the status message |
| `Deleting` / `DeletionFailed` | Asynchronous deletion in progress / failed |

### What you can do

- **Create a cluster** — a name (lowercase, starts with a letter, at most 40 characters, unique in
  the workspace, not containing `-driver` or `-worker`), driver CPU/memory and worker pool sizing (max workers, per-worker CPU/memory,
  idle timeout, task slots). The engine image is the app's pinned Sail version.
- **Get the cluster** — including lifecycle status and status messages.
- **Update resources** — change driver and worker sizing of an Active cluster; the driver is rolled.
- **Get endpoints** — the Flight SQL endpoint (port 32010, cluster-internal) and the registered SQL
  engine name.
- **Inspect instances** — status and log tails of the driver and workers.
- **Stop / start** — stopping scales the driver to zero and stops its workers; nothing runs (and
  nothing is billed for compute) until you start it again. Starting renews the cluster's token and
  brings the driver back with the current sizing. Sizing can be changed while stopped.
- **Auto-stop** — optional, per cluster: stop the cluster after a chosen idle time (5 minutes to
  7 days) during which no worker ran (workers start for distributed queries and tasks; a cluster with 0 max workers counts as always idle). Changing auto-stop does not restart the cluster.
- **Delete a cluster** — removes its driver, workers, service account and SQL engine
  registration.

### Cluster service account and data access

Each cluster runs as its own Tangram **service account** (shown on the cluster page). It is the
identity Sail presents to the catalogs it reads and writes. Before the engine can use a table, a
workspace admin grants that service account the roles listed in
[Give compute access to data](#give-compute-access-to-data), scoped to the tables
it may touch (or to all tables of an allowed database), in this workspace or another one.
Users never act as this identity directly:
every statement goes through the SQL proxy, which checks the user's own dataset privileges before
forwarding it.

## Applications (PySpark jobs)

Besides the interactive cluster, the app runs **PySpark applications as batch jobs**. An
application is a `SailApplication` resource of the workspace; it owns a folder for its files and a
service account its runs use to reach the catalogs.

### Define an application

- **Name** — lowercase letters, digits and dashes.
- **Main file** — the file name of the Python file that starts the job, e.g. `main.py`.
- **Streaming job** — off: a batch job that runs to completion; on: runs until stopped (see [Streaming applications](#streaming-applications)).
- **Arguments and environment** — passed to every run as `sys.argv` and env (a run can override both).
  Credentials go in the app's **Secrets** (write-only): an env entry `{"secretRef": "<key>"}` reaches the
  driver from a per-run Kubernetes Secret, never in the run's files or any response; plain values that look
  like credentials are refused. **Secret files** mount a secret read-only at `/var/run/secrets/tangram/<path>`
  on the driver and workers. Per-run Secrets are deleted when the run ends.
- **Driver sizing** and **max duration** — the run's driver; a run that exceeds the duration is failed.
- **Workers** (optional) — without workers the job runs inside the driver (local mode). With
  workers, the driver starts up to *max workers* workers on demand; *max
  workers × task slots* must cover the job's partitions.
- **State store** (streaming applications) — real-time queries keep their state in memory by
  default. Turn on RocksDB for large state: it lives on a scratch disk of the run pod and its workers
  (the node's disk), optionally capped by a size limit; a pod over the limit is restarted. Checkpoints
  stay the durable copy, so a restarted run reloads its state. Micro-batch queries always use memory.

### Files

Upload the application's files as versioned **libs**: `PyFile` (Python sources, placed in the run's
working directory so they import each other), `Wheel` (installed with pip before the job starts) or
`File` (copied as-is). Versions are `MAJOR.MINOR.PATCH` and only increase; a run normally takes the
**latest version of each lib** (an active [deployment generation](#ai-sre-deployment-api) pins its own versions). Record the git repository, branch and commit with an upload to keep
provenance. A version referenced by an active run cannot be deleted until the run ends. Source and
text files (Python, Scala, Java, SQL, config) can be previewed in the app.

Files are stored in a Tangram folder on the app's bucket, owned by the application: whoever may
run or update the application can read or write its files through the platform too.

### Runs

- **Run** — starts the job; optional per-run arguments, environment
  and worker sizing. The job's `spark` session is ready when the main file starts; the workspace's
  catalogs are reachable by name, `<catalog>.<database>.<table>`, with the application's service
  account (grant it the [required data roles](#give-compute-access-to-data) first).
  Each run has its own page.
- **Service-account token** — the catalogs authenticate with the run's token, a file in
  `/var/run/sail/run/` (default `service-account-token`; its path is in
  `TANGRAM_SERVICE_ACCOUNT_TOKEN_FILE`). It is short-lived (24 hours by default) and renewed in the
  file while the run is active, so read the file each time. A job can use it too, e.g. to call other
  Tangram APIs or a Kafka topic as the application; don't print it. Optionally the driver also gets
  an env var holding the token; a variable cannot be renewed, so such runs keep one token for their
  whole max duration.
- **Status** — `Pending` → `Running` → `Succeeded` / `Failed` / `Cancelled`, with a status message.
- **Cancel** — stops the run and its workers at once.
- **Logs** — driver and worker logs of a run, from the platform's log pipeline.
- **Stats** — the last run's status and run counts per status.

### What you can do

| Action on `SailApplication` | What it allows |
|---|---|
| `Create`, `Get`, `List` | create an application; read and list applications and their files |
| `UpdateLib`, `ListLib`, `ReadLib`, `DeleteLib`, `DeleteLibVersion` | upload files; list them; preview a source file; delete a lib or one of its versions |
| `Run`, `CancelRun`, `ListRuns`, `GetRunLogs`, `GetRunStats` | start and cancel runs; list them; read logs and stats |
| `Delete` | delete the application with its files, service account and run history (refused while a run is active) |

### Notifications and retries

Set under **⋯ → Run settings → Notifications and restarts**:

- **Notify on** (default: failures) — a failed run opens an incident on the application in AI SRE and
  the inbox; *failures and recovery* also resolves it when a later run succeeds; *off* stays quiet.
- **Severity** (default: critical for streaming, warning for batch) — critical incidents are also
  emailed to Ops admins; Slack gets incidents at or above the workspace's minimum Slack severity.
  Pick *Critical* for a batch job whose failure someone must see right away.
- **Retry on failure** (batch, off by default) — resubmits a failed run after 1, 2, 4 … minutes, at
  most *Max retries* times in a row. A newer run (yours or a Flow's) takes over: the pending retry is
  dropped and the count starts again. Errors a retry would
  repeat (bad SQL, missing modules, too few task slots) are not retried. Turn it on only when the job
  is safe to rerun after a partial write, and mind that a Flow that starts the job may retry too.

## Streaming applications

Turn on **Streaming job** for a job that runs until stopped (Structured Streaming). A streaming
application runs one at a time (a second run is refused while one is pending or running, since runs
share their queries' checkpoints) and gets:

- **Alerts** — failed and stalled runs open a critical incident by default (see [Notifications and retries](#notifications-and-retries)).
- **Stall detection** — a running run whose driver writes no logs for *Stalled after* minutes
  (default 10; 0 = off) is marked stalled.
- **Restart on failure** — a failed run is resubmitted after 1, 2, 4 … minutes, at most *Max
  restarts* times in a row (a run that stays up 5 minutes without stalling resets the count). Errors
  recognized as not retryable (such as missing classes or too few task slots) are not restarted.
- **Max duration** — raise it for streams (up to 10080 minutes = 7 days); a run past it is failed
  and, with restarts on, resubmitted.

### Reading Kafka

Runs see the workspace's Kafka topics as the `kafka` catalog: `spark.readStream.table("kafka.<cluster>.<topic>")`.
The run reads as the application's service account, so the job holds no Kafka credentials. Grant the
service account the Kafka cluster's *client* role and the *reader* role on the topic. Avro topics
decode with `from_avro(value, schema, {"schemaRegistryUrl": …, "schemaRegistryTokenFile": …})`;
writer schemas come from the registry, so the topic's schema may evolve.

### Micro-batch: Kafka → Delta Lake (or Iceberg)

```python
import os
from pyspark.sql import functions as F

events = (
    spark.readStream.option("startingOffsets", "earliest")
    .option("maxOffsetsPerTrigger", "200000")
    .option("failOnDataLoss", "false")          # continue if Kafka retention removed unread offsets
    .table("kafka.kafka.clickstream")
    .select(F.from_json(F.col("value").cast("string"), "event_id STRING, user_id STRING, ts TIMESTAMP").alias("e"))
    .select("e.*")
    .withColumn("event_date", F.to_date("ts"))
)

spark.sql("CREATE DATABASE IF NOT EXISTS delta.clickstream")
spark.sql("CREATE TABLE IF NOT EXISTS delta.clickstream.events "
          "(event_id STRING, user_id STRING, ts TIMESTAMP, event_date DATE) USING delta PARTITIONED BY (event_date)")

query = (
    events.writeStream.queryName("clickstream_events")   # a stable name keeps its checkpoint
    .format("delta").outputMode("append")
    .trigger(processingTime="30 seconds")
    .toTable("delta.clickstream.events")
)
while not query.awaitTermination(60):   # wait in short steps
    pass
```

Table sinks (Delta Lake, Iceberg) need micro-batch mode. This example creates the
target database and table, so grant the application's service account database
`owner` and table `owner` on the intended scope. If using an existing Delta database,
omit the example's `CREATE DATABASE` statement; database `viewer` and table `owner`
suffice to create its table. A sink that only
appends to an existing table needs table `writer` (and database `viewer` for Delta).

### Real-time mode

Real-time mode (`trigger(realTime=…)`) processes records as they arrive within long-running
batches, for sub-second latency. It supports stateless queries, unions, inner and outer stream–stream joins, and
one stateful operator per query (`count`, `sum`, `avg`, `min`, `max` aggregations; no session windows
or `DISTINCT` aggregates), in `update` output mode, and only these sinks: **kafka, foreach, console, memory, noop** — not tables and not
`foreachBatch`. Large state can live in the **RocksDB state store** (see [Define an application](#define-an-application)).

```python
from pyspark.sql import functions as F

counts = (
    spark.readStream.table("kafka.kafka.clickstream")
    .select(F.col("key").cast("string").alias("user_id"))
    .groupBy("user_id").count()
)
query = (
    counts.writeStream.queryName("clicks_per_user")
    .format("console").outputMode("update")
    .trigger(realTime="5 seconds")   # each real-time batch runs this long, then commits its checkpoint
    .start()
)
while not query.awaitTermination(60):
    pass
```

To land real-time results in a table, write them to a Kafka topic and ingest that topic with a
micro-batch application.

#### Autoscaling real-time queries

With the **dataflow** real-time engine, a query can change its parallelism (how many tasks each
stage runs) while it runs. It scales up when its tasks are busy or its Kafka backlog grows, and
down by at most half after a quiet period. A switch takes effect at the next commit: nothing is
cancelled or replayed. It needs the dataflow engine and an application with **workers** (in local
mode there are no task statistics to scale on). Autoscaling is off by default. Set it in the job before
starting the query:

```python
spark.conf.set("spark.sail.streaming.realTime.engine", "dataflow")        # required for autoscaling
spark.conf.set("spark.sail.streaming.realTime.autoscale.enabled", "true")
spark.conf.set("spark.sail.streaming.realTime.autoscale.minParallelism", "2")
spark.conf.set("spark.sail.streaming.realTime.autoscale.maxParallelism", "16")
```

| Setting (`spark.sail.streaming.realTime.autoscale.*`) | Default | What it does |
|---|---|---|
| `enabled` | `false` | Turns autoscaling on (needs the `dataflow` engine). |
| `minParallelism` / `maxParallelism` | 1 / the query's starting parallelism | Bounds. Raise `maxParallelism` to let the query grow beyond where it started; it must fit in *max workers × task slots*. |
| `targetUtilization` | 0.7 | The share of time the tasks should be busy. |
| `scaleUpEpochs` / `scaleDownEpochs` | 2 / 10 | How many epochs must call for a change before scaling up / down. |
| `stabilizationEpochs` | 3 | Epochs to wait after a change before the next one. |
| `catchUpDuration` | 300 s | How fast a backlog should be worked off when scaling up for it. |

Spark's `spark.streaming.dynamicAllocation.enabled`, `.minExecutors` and `.maxExecutors` work as
aliases. A restarted query resumes at the parallelism of its last commit.

#### Restart backoff

After a retryable failure, a real-time query restarts inside the run with exponential backoff (as in
Flink); planning, configuration, schema and unsupported-operation errors stop it at once. Each part is a
setting, read when the query starts:

| Setting (`spark.sail.streaming.realTime.*`) | Default |
|---|---|
| `restartAttempts` (restarts in a row; `0` fails the query at the first failure, negative: no limit) | `3` |
| `restartInitialBackoff` | `1s` |
| `restartMaxBackoff` | `60s` |
| `restartBackoffMultiplier` | `1.5` |
| `restartJitter` | `0.1` |
| `restartResetAfter` (after this long without a failure, the delay and the restart count start over) | `1h` |

An invalid value fails the query's start, naming the setting. These restarts are separate from
the application's **Restart on failure**, which resubmits a failed run.

### Writing Kafka

The `kafka` catalog is read-only; write with the `kafka` format through the cluster's Tangram-native
listener (port 9095), authenticated with the run's service-account token file. Grant the
service account the topic's *writer* role. Set the bootstrap address in the application's
environment (here `KAFKA_BOOTSTRAP`).

```python
import os

kafka = {
    "kafka.bootstrap.servers": os.environ["KAFKA_BOOTSTRAP"],            # e.g. <cluster>-kafka-bootstrap:9095
    "kafka.security.protocol": "SASL_PLAINTEXT",
    "kafka.sasl.mechanism": "OAUTHBEARER",
    "kafka.sasl.jaas.config": "org.apache.kafka.common.security.oauthbearer.OAuthBearerLoginModule "
                              f'required tokenFile="{os.environ["TANGRAM_SERVICE_ACCOUNT_TOKEN_FILE"]}";',
}

query = (
    counts.selectExpr("CAST(user_id AS STRING) AS key", "CAST(count AS STRING) AS value")
    .writeStream.queryName("clicks_per_user_out")
    .format("kafka").options(**kafka)
    .option("topic", "clicks-per-user")
    .outputMode("update")
    .trigger(realTime="5 seconds")
    .start()
)
```

The token file is renewed while the run is active, and the sink reads it again, so long runs
keep their access.

#### Exactly-once delivery

By default the Kafka sink is **at-least-once**: after a failure, records of the batch being
written can appear twice. Set `deliveryGuarantee` to `exactly-once` to deliver each row once:

```python
query = (
    events.selectExpr("CAST(event_id AS STRING) AS key", "to_json(struct(*)) AS value")
    .writeStream.queryName("orders_out")
    .format("kafka").options(**kafka)
    .option("topic", "orders-clean")
    .option("deliveryGuarantee", "exactly-once")
    .option("markerTopic", "orders-clean-markers")    # compacted, used only by this sink
    .trigger(processingTime="10 seconds")
    .start()
)
```

- Each batch (or real-time epoch) is staged in the checkpoint and written to Kafka in
  transactions after it commits, so **consumers must read with `isolation.level=read_committed`**.
  Every row appears exactly once, but a batch is not visible all at once: each sink partition
  publishes its part on its own, shortly after the commit. A Sail or Spark job reading the topic sets
  `.option("kafka.isolation.level", "read_committed")`.
- **Marker topic** — create it in the Kafka app with `cleanup.policy=compact` (in the topic's
  config), one per sink. Grant the service account the *reader* and *writer* roles on it. The sink
  checks at every start that the topic is compacted and that it still belongs to this
  sink.
- Works in micro-batch and real-time mode, with both real-time engines.
- Options: `transactionalIdPrefix` (default `sail-<query id>`; two queries must not share one) and
  `maxUnpublishedUnits` (default 2; dataflow engine only: how many committed epochs may wait to
  be published before new ones wait). Micro-batch and the batch real-time engine publish each batch
  before starting the next. Keep **Checkpoint batches to keep** above `maxUnpublishedUnits`.

### Custom sinks: `foreach`

`writeStream.foreach(writer)` calls your code for every row, in micro-batch and real-time
queries. The writer is an object with `open(partition_id, epoch_id)`, `process(row)` and
`close(error)`, or a plain function of a row:

```python
import json, urllib.request

class Webhook:
    def open(self, partition_id, epoch_id):
        self.rows = []
        return True                     # False skips this partition's rows
    def process(self, row):
        self.rows.append(row.asDict())
    def close(self, error):
        if error is None and self.rows:
            req = urllib.request.Request("https://hooks.example.com/alerts",
                                         data=json.dumps(self.rows, default=str).encode(),
                                         headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10)

alerts.writeStream.queryName("alerts_webhook").foreach(Webhook()).start()
```

An error while processing rows, or a cancelled task, is passed to `close` once `open` has
succeeded; `close` is not guaranteed to run (a lost worker never calls it), so don't rely on it alone
for cleanup. A retried task calls the writer again for
the same partition and epoch, so make the writer idempotent (for example, key each write by a
stable record id, or by `(partition_id, epoch_id)` when the partitioning is deterministic). For writes to tables, use micro-batch mode with a table sink.

### Checkpoints

A streaming query without its own `checkpointLocation` keeps its checkpoint in the application's
run storage under `checkpoints/<queryName>`, the same folder for every run of the application. A new
run, a restart or an updated lib resumes from the last committed batch, as long as the query stays
compatible (changing stateful operators breaks the checkpoint).

- Keep `queryName` stable; a new name starts over (from `startingOffsets`).
- A run that sets any `AWS_*` env keeps its own AWS settings and gets no default checkpoint and no
  Sail UI history; give its queries an explicit, durable `checkpointLocation`.
- Deleting and recreating the application gives it new run storage, so its queries start over.
- Only the latest batches are kept (see [Retention](#retention)).
- A `memory` sink does not recover from a checkpoint in real-time (`update`) mode; give such queries
  a new `queryName` or use a durable sink.

## Sail UI

Every run has the **Sail UI** (the run row's *Sail UI* button): jobs, stages, SQL plans, and for
streaming queries their batches, input and processing rates, state and Kafka offsets. Clusters have
it too, while their driver runs.

Finished runs open their **History**: the same pages rendered from the run's event logs, with the
application's earlier runs to compare. Long streaming runs keep only a recent window of history
(see [Retention](#retention)).

## Retention

Set per application under **Run history** (each field's info icon explains it); empty fields use the
defaults.

| Setting | Default | What it does |
|---|---|---|
| Keep finished runs for | 30 days | Older finished runs leave the run list with their history. |
| Always keep the newest | 20 runs | Finished runs kept in the list whatever their age. |
| Sail UI history window | 24 h streaming, 168 h batch | The running driver deletes its own history older than this, so long streams stay small. It also deletes ended runs' history once all of it is older, hourly while it runs; the run list follows the two settings above. |
| Checkpoint batches to keep | 100 | Streaming queries keep the checkpoint records (offsets, commits, state) of this many latest batches and delete older ones. |

The first two apply to existing finished runs at the next hourly sweep. The history window and
checkpoint batches apply to runs started after the change; a running stream keeps the values it
started with until it is restarted. Active runs and checkpoint folders are never removed.

## Engine settings

Tune the engine per cluster (**Settings** tab; applying restarts the driver) or per application
(**⋯ → Run settings**; each run keeps the values it started with). Empty fields use the defaults.

| Setting | Default | What it does |
|---|---|---|
| Task metrics | On | Busy, idle and backpressure times per task, shown in the Sail UI's **Backpressure** tab. Kept in the driver's memory. Off empties that tab. |
| Task metrics window | 60 min | How far back the Backpressure tab can look. Longer windows use more driver memory. |
| Default parallelism | Max workers × task slots ÷ 4 (CPU cores without workers) | Partitions per stage, so how many tasks a stage runs at once. With workers it can be at most half of max workers × task slots, since a shuffle runs two stages at once; keep it at a quarter for plans with several stages. |
| Shuffle partitions (applications) | 200 (fixed, as in Spark) | `spark.sql.shuffle.partitions`: partitions of `REPARTITION` hints without a count and the state of new stateful streaming queries (fixed once a query has a checkpoint). Joins and aggregations follow **Default parallelism** instead. A query's own `spark.conf.set` wins. |

An application's environment variables can't set the variables behind these settings.

## Catalogs

Sail supports both Apache Iceberg and Delta Lake. Sail is the compute; Tangram SQL owns the
catalogs. Tables are addressed by their Tangram SQL
catalog name — `<catalog>.<database>.<table>`, e.g. `iceberg.sales.orders`, `delta.events.clicks`,
or another workspace's catalog such as `finance_iceberg.reports.monthly`.

- Any Iceberg or Delta Lake catalog registered in Tangram SQL can be used, including other workspaces'
  catalogs: grant the engine's (or application's) service account roles there and it works, with
  no cluster change or restart.
- `CREATE TABLE` without `USING` creates the table in the target catalog's format.
- Reads, `INSERT`, `CREATE TABLE … AS SELECT`, `MERGE`, `UPDATE` and `DELETE` work on Iceberg and
  Delta Lake tables alike, and a job or query can read one format and write the other.

### Delta Lake maintenance

Compact small files and remove old ones from a job or a SQL notebook on the cluster:

```sql
-- compact only recent partitions; time functions use the query's start time
OPTIMIZE delta.clickstream.events WHERE event_date >= date_sub(current_date(), 1);

-- delete obsolete files older than 7 days; files of the current table are kept
VACUUM delta.clickstream.events RETAIN 168 HOURS;
```

`OPTIMIZE` over a large table runs in waves when it needs more task slots than the cluster has,
so a small cluster finishes it too (more slowly).

## Lineage

Sail jobs record the lineage of every write they commit, shown in the dataset's lineage panel:

- **Tables** — the tables a write read, linked to the table it wrote.
- **Columns** — for each written column, the source columns it comes from.
- **Version** — the table version the write created (Delta Lake version, Iceberg snapshot), with the
  table's commit history.
- **Job** — the application and the run that wrote it, with a link to the run, and the SQL statement
  when the write was SQL.

It covers `INSERT`, `CREATE TABLE … AS SELECT`, DataFrame `writeTo` / `saveAsTable` / `insertInto`,
`MERGE` and `UPDATE`. A write that fails or changes nothing records nothing. Queries sent to a
cluster through the Tangram SQL proxy record their lineage too.

## Querying

The Active cluster is registered as a SQL engine. Connect through the Tangram SQL proxy with any
PostgreSQL client, or pick the engine in a SQL notebook, and run Spark SQL against Iceberg and
Delta Lake tables.

## AI SRE deployment API

The app implements the `ai-sre-deploy/v1` capability for **batch** applications, so AI SRE can deploy a
fix to a Python file, prove it and roll it back. (The app manifest has no capability field yet; this section
and the OpenAPI descriptions declare it.) Operation ids, under `/api/v1/applications/{app}/deploy/`:

| Operation id | Request | Action |
|---|---|---|
| `deployCurrent` | `GET current` | `Get` |
| `deployRunFacts` | `GET runs/{runId}/facts` | `Get` |
| `deployLastGood` | `GET last-good?before=<instant>` | `Get` |
| `deployRuns` | `GET runs?epoch=<n>&cursor=&limit=` | `Get` |
| `deployConfigRefCurrent` | `GET config-refs/current` | `Get` |
| `deployDownload` | `GET libs/{lib}/versions/{version}/content` (bytes, at most 20 MiB, `X-Content-SHA256`) | `ReadLib` |
| `deployStage` | `POST stage` | `UpdateLib` |
| `deployActivate` | `POST activate` | `UpdateLib` |
| `deployRun` | `POST run` | `Run` |

- A **generation** pairs a complete set of lib versions with an immutable configuration snapshot
  (`configRef`, `configDigest`: entry file, arguments, env with secret references, secret files, sizing, max
  duration, run retention). Every
  activation increases the application's **epoch**.
- While no generation is active, runs behave as always (latest lib versions, the current settings). While
  one is active, every new run, manual or not, uses exactly its lib versions and configuration; later
  uploads and settings edits take effect only through a new generation.
- Every run records the generation and epoch it was submitted under, its configuration reference and the
  SHA-256 of each file (recorded at upload; files uploaded before this have none and cannot be patched:
  upload them again as a new version).
- Responses never carry secret values: references stay `{"secretRef": key}`; credential-looking plain values and
  arguments are `"<hidden>"`.
- Stage, activate and run take an `idempotencyKey`: the same key returns the same result.
- Lib versions of a staged or retained generation cannot be deleted, and an application with generations
  cannot be deleted.
- Streaming applications are not supported yet: stage, activate and run refuse them, and an application
  with an active generation cannot be turned into a streaming one.

## What's new

**0.1.13** (engine `sail:0.7.2-streaming.7`, amd64 and arm64)

- **Exactly-once Kafka sink** — `option("deliveryGuarantee", "exactly-once")` writes each output
  row once, as seen by `read_committed` consumers, across failures and restarts (see [Writing Kafka](#writing-kafka)).

**0.1.12** (engine `sail:0.7.2-streaming.6`)

- **`foreach` sink** — `writeStream.foreach(writer)` in micro-batch and real-time queries (see
  *Custom sinks: `foreach`*).
- **Real-time autoscaling** — the dataflow engine changes a query's parallelism with its load,
  without replaying or cancelling work (see [Autoscaling real-time queries](#autoscaling-real-time-queries)).
- **Real-time restart backoff** — the delays between restarts of a failed real-time query are
  settings (see [Restart backoff](#restart-backoff)).
- **Faster recovery from a lost worker** — a real-time query notices a deleted worker within
  seconds and restarts on a new one, instead of waiting two minutes.
- **Large jobs on small clusters** — a job that needs more task slots than the cluster has (such as
  Delta Lake `OPTIMIZE` over a whole table) runs in waves instead of failing.
- **More resilient batch jobs** — a failed Delta Lake write task is retried instead of failing
  the job; shuffle output lost with a worker is recomputed.
- **Time functions in Delta Lake `OPTIMIZE`** — `current_date()`, `now()` and
  `current_timestamp()` work in its `WHERE` clause (see [Delta Lake maintenance](#delta-lake-maintenance)).
- **Kafka reads ask only for their topics** — a query subscribed to named topics no longer asks the
  brokers about every topic, so it no longer causes access checks or audit entries for topics it
  doesn't read.

## Trademarks

Sail and LakeSail are trademarks of LakeSail, Inc.; the Sail logo is used unmodified from the
[LakeSail media kit](https://lakesail.com/media-kit/). Apache Spark and Spark are trademarks of the
Apache Software Foundation. This app is built by Tangram and is not affiliated with or endorsed by
LakeSail, Inc. or the Apache Software Foundation.
