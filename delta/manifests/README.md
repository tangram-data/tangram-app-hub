# Delta Lake

Create Delta Lake tables in your Tangram workspace and use the same data from multiple
SQL engines. Delta Lake keeps a transaction log alongside the data files, supporting
consistent reads, table history and schema changes.

The app provides one catalog named `delta`. Databases group tables, and their files
live in Tangram storage folders.

## Create and query your first table

1. Install Delta Lake from App Hub. Open **Create database**, enter `sales` and select
   or create a storage bucket.
2. Create or select a Sail or Spark SQL engine.
3. Grant the engine's service account access to the database and tables. For this
   example it needs database `viewer` and table `owner` scoped to the new tables.
   Your own account also needs permission to create and query them.
4. Select the engine in a Tangram SQL notebook and run:

   ```sql
   CREATE TABLE delta.sales.orders (id BIGINT, amount DOUBLE) USING delta;
   INSERT INTO delta.sales.orders VALUES (1, 42.50);
   SELECT * FROM delta.sales.orders;
   ```

   The result should contain the row you inserted.
5. Open the table in the Delta app to see its schema, history and maintenance options.

Use new database/table names if `sales.orders` already exists. Names use lower-case
letters, digits and underscores and must not start with a digit.

## Choose an engine

| Engine | What you can do with Delta tables |
|---|---|
| Sail / Spark | Read, write, create/alter tables and run maintenance. |
| Trino | Read, insert, update, delete, merge, create and alter tables. |
| DuckDB / Duckling | Read and insert rows. |
| StarRocks | Read tables. |

## Access

Grant the engine's service account database `viewer` and table `reader` for reads.
Use table `writer` for writes, or `owner` to create or manage tables. Tangram also
checks the submitting user's data permissions when SQL goes through the proxy.

Engines receive short-lived storage credentials scoped to the table and the access
allowed; they do not receive workspace-wide bucket keys.

## Table maintenance

Delta tables accumulate small files, unreferenced files and soft-deleted rows as they are written. The **Maintenance**
tab keeps them in shape:

- **Health at a glance**: data files (and how many are under 32 MiB), average file size, total size, deletion vectors
  and deleted rows, the layout (partitioned, clustered or unpartitioned) and the current version, with a hint when
  compaction or a purge is due.
- **A maintenance policy**: pick a Sail or Spark engine and turn on the jobs you want, each on its own schedule
  (hourly, daily, weekly or a custom cron):

  | Job | What it does |
  |---|---|
  | Optimize | Bin-packs small files into larger ones (`OPTIMIZE`), optionally only `WHERE` a partition-column filter, or Z-ordered by up to 32 columns (not for liquid-clustered tables). |
  | Vacuum | Deletes files no table version in the retention window references (`VACUUM ... RETAIN n HOURS`, 168 hours to 10 years). |
  | Purge soft-deleted rows | Rewrites files with deletion vectors so deleted rows are gone for good (`REORG TABLE ... APPLY (PURGE)`). |

- **Run now**, **Pause / Resume**, and **Recent runs** with each run's result (files added and removed). The tab shows
  a warning when a table has no policy, and an error when a job's last run failed.

Only table owners change the policy; everyone else who can read the table sees it read-only.

**Safety.** Vacuum never deletes files a version inside its retention window still uses (at least 7 days), so a rerun
is always safe; failed runs retry automatically.

**From SQL.** The same commands run on Sail and Spark directly:

```sql
OPTIMIZE delta.sales.orders;
OPTIMIZE delta.sales.orders WHERE order_date >= '2026-01-01' ZORDER BY (customer_id);
VACUUM delta.sales.orders RETAIN 168 HOURS;
REORG TABLE delta.sales.orders APPLY (PURGE);
```

StarRocks, Trino and DuckDB don't run Delta maintenance.

## Versions

| Component | Version |
|---|---|
| Catalog server (Delta log reads and commits) | Delta Kernel 4.3.1 (Java) |
| Catalog API | Unity Catalog REST API 2.1 (subset) |
| Sail | Sail 0.7.2 (Tangram build): read, write, DDL |
| Spark | Delta Lake 4.3.1 (`delta-spark`): read, write, DDL |
| DuckDB / Duckling | DuckDB 2.0.0 with its `delta` extension: read, INSERT |
| StarRocks | StarRocks 4.1.6 (Tangram build): read-only |
| Trino | Trino 484 with Tangram's `tangram_delta` connector: read, INSERT/UPDATE/DELETE/MERGE, ALTER, CREATE TABLE [AS] |

## API compatibility

The catalog implements a subset of Unity Catalog REST API 2.1 at
`/api/2.1/unity-catalog`. Commits go directly to the Delta log in storage; engines
can share the same tables without copying data.

## If a query fails

Check that the engine is running and that both your account and its service account
have the required permissions. For writes or maintenance, check the engine support
table above before changing SQL.

## Trademarks

- Delta Lake is a trademark of LF Projects, LLC. Unity Catalog is a trademark of LF Projects, LLC.
- PostgreSQL™ is a registered trademark of the PostgreSQL Community Association of Canada.
