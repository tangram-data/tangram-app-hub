# Trino — User Guide

The Trino app runs [Trino](https://trino.io), the distributed SQL engine, in your workspace. Each cluster is one
coordinator plus workers (a fixed count, or autoscaled between a minimum and a maximum), reads and writes the **Apache Iceberg** tables of your Tangram SQL
catalogs, reads their Iceberg views and **Delta Lake** tables, and is registered as a SQL engine — queryable through the Tangram SQL proxy from any PostgreSQL client,
SQL notebooks, dashboards and flows.

A workspace can run several clusters, each with its own name and sizing.

## Create a cluster

Open the app, choose **New cluster**, pick a name, the number of workers (0 runs a single node that also executes
queries) or turn on **Autoscale workers** with a minimum and maximum, and the per-node CPU and memory. The cluster is ready when its status turns **Active** (about a minute).

## Grant data access

A cluster reads and writes data as **its own service account** (shown on the cluster page), never as the
querying user. Grant that account roles on the databases the cluster should use:

- Iceberg: the `ai.tangram/iceberg` Table `reader` (read-only) or `owner` (create and write) role on a database's
  tables, and the View `reader` role to read its views.
- Delta: the `ai.tangram/delta` Database `viewer` role and the Table `reader` role (`writer` to write, `owner` for
  `CREATE TABLE` and `ALTER TABLE`).
- Creating and dropping databases (`CREATE SCHEMA` / `DROP SCHEMA`, e.g. a dbt project's schema): the Iceberg
  Database `owner` role on `<workspace>/*`, plus the View `owner` role on `<workspace>/*/*` scoped to the databases
  `<workspace>/*` (Trino lists a database's views before dropping it). `DROP SCHEMA IF EXISTS` of a missing database
  is a no-op.

Queries are still authorized per user by the SQL proxy (the user needs access to the table *and* the cluster's
account does); a missing cluster grant is refused up front with what to grant.

Users need the cluster's **viewer** role to query it.

## Query

Pick the cluster as the engine in the SQL workspace, or connect with a PostgreSQL client to the SQL proxy and run
Trino SQL, naming tables as `<catalog>.<database>.<table>`:

```sql
SELECT customer, sum(amount) FROM iceberg.sales.orders GROUP BY 1;
CREATE TABLE iceberg.sales.daily AS SELECT date_trunc('day', ts) AS day, sum(amount) AS total
  FROM iceberg.sales.orders GROUP BY 1;
INSERT INTO iceberg.sales.orders VALUES (4, 'dave', 3.5, TIMESTAMP '2026-11-04 09:00:00');
```

Reads, `INSERT`, `UPDATE`, `DELETE`, `MERGE`, `CREATE TABLE [AS]`, `DROP TABLE` and `CREATE/DROP SCHEMA` run
natively in Trino against the workspace Iceberg catalog. Table data is accessed with short-lived credentials the
catalog vends per table.

**Iceberg views** (written by any engine) are read through Trino: the SQL proxy expands the view, transpiling its SQL
to Trino, and checks each base table against the reading user. A view over tables that have row filters or column
masks for that user is refused on Trino (they can't be applied inside the view yet); query the tables directly.
Views must name their tables as `<catalog>.<database>.<table>`.

**Delta Lake** tables are read and written on Trino: `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `MERGE`,
`ALTER TABLE` (columns, properties), `CREATE TABLE` and `CREATE TABLE ... AS SELECT` (the Delta catalog assigns the
location). Every query reads the table's latest commit; writes commit straight to the Delta log with conditional
writes, so concurrent writers (Trino, Spark, Sail) are safe. `CREATE OR REPLACE`, `DROP TABLE` and Delta databases
run on Spark or Sail. The cluster image (`ghcr.io/tangram-data/trino`) adds a small
connector that uses the Delta catalog's Unity Catalog API as metastore and its per-table credentials for storage.

**dbt**: flows run dbt on a Trino cluster with the `tangram_trino` adapter (tables, incremental append / merge /
delete+insert, seeds, snapshots, tests); models build into an Iceberg catalog. dbt views are not supported.

## Operate

- **Configure** changes the worker count, autoscaling or node sizing. Worker count and worker CPU changes drain
  workers one at a time (running queries finish first). Changing the coordinator, worker memory or the image
  restarts the cluster (running queries fail; catalogs are re-created automatically).
- **Autoscaling** (min/max workers): the app adds up to two workers when workers have stayed CPU-saturated (80% of
  their requested CPU) while running queries, or their query memory above 85%, for a minute; it drains one idle worker after ten quiet minutes (the
  remaining workers would stay at most half busy). Draining lets a worker's running queries finish before it is
  removed; if load returns during a drain, the worker is put back to work instead. At most one scaling step every two
  minutes; workers that can't be scheduled are reported on the cluster. The cluster page shows ready/target workers.
- **Stop** scales the cluster to zero; **Start** brings it back. A stopped cluster does not start on queries.
- **Instances** shows the coordinator and workers with live CPU and query-memory bars. Open one for its load, its
  lifecycle, the queries running on it (with the Tangram user who runs each one) and its logs; **Drain** takes a worker
  out of service gracefully (running queries finish) and starts a replacement.
- Queries run in Trino as the Tangram user (or service account) behind them, so Trino's own query lists show who
  ran what.
- **Delete** removes the pods, credentials and the engine service account. Iceberg tables are not touched.

## Limits (0.1.0)

- Delta tables are dropped or replaced, and Delta databases created and dropped, on Spark or Sail; Iceberg views are
  read-only (create views on Spark, Sail or StarRocks).
- `ALTER TABLE ... RENAME` is not supported.
- The coordinator is reachable only inside the cluster, through the SQL proxy.
