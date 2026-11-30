# Trino — User Guide

Trino is a fast SQL engine for large data. This app runs Trino clusters in your workspace. A cluster can query and
change the **Iceberg** and **Delta Lake** tables in your workspace's catalogs.

You query a cluster like any other Tangram SQL engine: from the SQL workspace, notebooks, dashboards, flows, or any
PostgreSQL client connected to the Tangram SQL proxy.

A workspace can have several clusters, each with its own name and size.

## Create a cluster

1. Open the app and choose **New cluster**.
2. Give it a name.
3. Choose how many workers it has:
   - a fixed number (0 means one machine does everything, fine for small data), or
   - turn on **Autoscale workers** and set a minimum and maximum; the app adds and removes workers as the load
     changes.
4. Pick the CPU and memory for the coordinator and for each worker.

The cluster is ready when its status shows **Active**, usually after about a minute.

## Give the cluster access to your data

A cluster reads and writes data with **its own service account**, shown on the cluster page. Grant that account roles
on the data it should use:

| To let the cluster… | Grant its service account |
| --- | --- |
| read Iceberg tables | `ai.tangram/iceberg` Table **reader** |
| create and change Iceberg tables | `ai.tangram/iceberg` Table **owner** |
| read Iceberg views | `ai.tangram/iceberg` View **reader** |
| read Delta tables | `ai.tangram/delta` Database **viewer** and Table **reader** |
| write to Delta tables | `ai.tangram/delta` Table **writer** |
| create or change Delta tables | `ai.tangram/delta` Table **owner** |
| create and drop databases (for example a dbt project's schema) | Iceberg Database **owner** on `<workspace>/*`, and View **owner** on `<workspace>/*/*` |

Each person still needs access too: a query only runs if **both** the person **and** the cluster may read the
table. If the cluster is missing a role, the error says which role to grant.

To query a cluster, a person needs the cluster's **viewer** role.

## Query

Choose the cluster as the engine in the SQL workspace, then write normal Trino SQL. Name tables in full, as
`catalog.database.table`:

```sql
SELECT customer, sum(amount) FROM iceberg.sales.orders GROUP BY 1;

CREATE TABLE iceberg.sales.daily AS
  SELECT date_trunc('day', ts) AS day, sum(amount) AS total
  FROM iceberg.sales.orders GROUP BY 1;

INSERT INTO iceberg.sales.orders VALUES (4, 'dave', 3.5, TIMESTAMP '2026-11-04 09:00:00');
```

### What you can do on Iceberg and Delta

| | Iceberg | Delta Lake |
| --- | --- | --- |
| Read (`SELECT`) | Yes | Yes |
| Change rows (`INSERT`, `UPDATE`, `DELETE`, `MERGE`) | Yes | Yes |
| Create tables (`CREATE TABLE`, `CREATE TABLE AS SELECT`) | Yes | Yes |
| Drop or replace a table | Yes | No — use Spark or Sail |
| Create or drop a database | Yes | No — use Spark or Sail |
| Query views | Yes | — |
| Create views | No — use Spark, Sail or StarRocks | — |

Some details:

- **Views:** a view made by any engine can be queried on Trino. If a table inside the view has row filters or
  column masks for you, Trino can't apply them inside the view yet, so it refuses the view; query the tables
  directly instead.
- **Delta:** Trino always reads a table's latest data, and can change a table's columns and properties
  (`ALTER TABLE`). It is safe to write to the same Delta table from Trino, Spark and Sail at the same time.
- **dbt:** flows can run dbt on a Trino cluster (adapter `tangram_trino`). Models are built as Iceberg tables; dbt
  views are not supported.

## Scaling

With **Autoscale workers** on, the app watches the workers:

- **Adding:** if the workers stay busy for a minute (CPU above 80% of what they were given while running queries,
  or query memory above 85%), it adds up to two workers.
- **Removing:** after ten quiet minutes, it removes one worker.
- It changes the size at most once every two minutes, and never goes below the minimum or above the maximum.

A worker is always removed **gracefully**: it stops taking new work, finishes the queries it is running, and only
then shuts down. If the load comes back while a worker is shutting down, it goes back to work instead.

## Watch and manage a cluster

- **Settings** changes the number of workers, autoscaling, or the CPU and memory.
  - Changing the number of workers or the workers' CPU replaces workers one at a time. Running queries finish
    first.
  - Changing the coordinator, or the workers' memory, restarts the whole cluster. Queries running at that moment
    fail.
- **Instances** lists the coordinator and the workers, with live CPU and memory bars. Click one to see its load, the
  queries it ran in the last 15 minutes, and its logs. Click a query to see its full SQL, where its time went, any
  error, and its query plan. **Drain** retires one worker gracefully and starts a new one in its place.
- Queries show the Tangram user or service account who ran them.
- **Stop** shuts the cluster down; **Start** brings it back. A stopped cluster does not start by itself when someone
  queries it.
- **Delete** removes the cluster and its service account. Your tables are not touched.

## Not supported yet

- Dropping or replacing a Delta table, and creating or dropping a Delta database. Use Spark or Sail.
- Creating Iceberg views. Use Spark, Sail or StarRocks.
- Renaming a table (`ALTER TABLE … RENAME`).
- Connecting to a cluster directly with a Trino client. Use the Tangram SQL proxy instead.
