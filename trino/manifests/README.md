# Trino

Run Trino SQL clusters in your workspace to query and change your **Iceberg** and **Delta Lake** tables. Use a
cluster like any Tangram SQL engine: SQL workspace, notebooks, dashboards, flows, or a PostgreSQL client.

## Before you start

Install the Iceberg or Delta catalog app for the tables you want to use. To read Snowflake-managed Iceberg
tables, install the Snowflake connector (0.1.1 or later) and see its README. You need
permission to create a Trino cluster and to query its datasets. A workspace admin
may need to grant the new cluster's service account data access.

## Create a cluster

1. Open the app → **New cluster** → enter a name.
2. Choose workers: a fixed number (0 = one machine, for small data), or turn on **Autoscale workers** with a
   minimum and maximum.
3. Choose CPU and memory (1 to 256 GiB per machine). The **coordinator** plans queries; **workers** run them.

Ready when the status shows **Active** (about a minute).

## Give it access to data

The cluster uses **its own service account** (shown on its page). Grant that account:

| To… | Grant |
| --- | --- |
| Read Iceberg tables | Iceberg Table **reader** |
| Write or create Iceberg tables | Iceberg Table **owner** |
| Read Iceberg views | Iceberg View **viewer** |
| Read Delta tables | Delta Database **viewer** + Table **reader** |
| Write Delta tables | Delta Table **writer** |
| Create or alter Delta tables | Delta Table **owner** |
| Create or drop databases (e.g. for dbt) | Iceberg Database **owner** on `<workspace>/*` + View **owner** on `<workspace>/*/*` |

A query runs only if **both** the person and the cluster have access. People also need the cluster's **viewer**
role. If a role is missing, the error tells you which.

## Query

Pick the cluster as the engine, then write Trino SQL with full table names (`catalog.database.table`):

Run `SELECT 1 AS connected;` first; it should return one row containing `1`.
Then query an existing table, replacing the example names with your own:

```sql
SELECT customer, sum(amount) FROM iceberg.sales.orders GROUP BY 1;
```

| | Iceberg | Delta |
| --- | --- | --- |
| Read, insert, update, delete, merge | Yes | Yes |
| Create a table (incl. `CREATE TABLE AS SELECT`) | Yes | Yes |
| Replace a table (`CREATE OR REPLACE`) | Yes | Yes |
| Drop a table | Yes | Yes |
| Rename a table (within its database) | Yes | Yes |
| Create or drop a database | Yes | Yes |
| Create, query and drop views | Yes | — |

- **Views** work across engines: a view made on Trino can be read on Spark, Sail or StarRocks, and the other way
  round. Your row filters and column masks apply inside views too.
- **Delta:** you can also change a table's columns (`ALTER TABLE`). Trino, Spark and Sail can safely write the same
  table at the same time.
- **dbt:** use the `tangram_trino` adapter in flows. Models are built as Iceberg tables; dbt views aren't supported.

## Autoscaling

- **Adds** up to 2 workers when workers stay busy for 1 minute (CPU over 80% or query memory over 85%).
- **Removes** 1 worker after 10 quiet minutes.
- At most one change every 2 minutes, always within your min and max.

Workers leave gracefully: they finish their running queries first. If load returns, they go back to work.

## Manage

- **Settings:** change workers, autoscaling, CPU or memory.
  - Worker count: workers are added or removed gracefully.
  - Worker CPU: workers are replaced one at a time; queries finish first.
  - Coordinator size or worker memory: the cluster restarts; running queries fail.
- **Instances:** live CPU and memory per machine. Click one for its recent queries (last 15 minutes) and logs;
  click a query for its SQL, timing, error and plan. **Drain** replaces one worker gracefully.
- **Restart coordinator** (in the ⋯ menu): starts a new coordinator, for example when it's stuck or out of memory.
  Running queries fail; workers and catalogs reconnect on their own.
- **Stop / Start:** a stopped cluster doesn't start by itself on a query.
- **Delete:** removes the cluster. Your tables are kept.

## Monitoring

Each cluster gets a dashboard (**Monitoring** on the cluster page) and five alerts: coordinator down, a node out of
memory or crashed, heap nearly full, queries waiting with no room to add workers, and queries failing. Each alert's
runbook note says what to check and which action fixes it, so whoever is notified, or the AI SRE agent, can act on it.
**Recent failures** lists the queries that failed in the last minutes and why.

## Not supported yet

- Changing a Delta table's comment or owner: Tangram's Delta catalog can't do this on any engine yet.
- Moving a table to another database by renaming it (create the copy there and drop the original).
- Connecting directly with a Trino client (use the Tangram SQL proxy).
