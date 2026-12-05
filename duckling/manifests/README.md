# Duckling

Run DuckDB SQL in your Tangram workspace. A Duckling **instance** provides compute;
your tables can live in Iceberg, Delta Lake or a DuckLake catalog.

| You want to… | Use |
|---|---|
| Query or write the workspace's Iceberg tables | The Iceberg catalog. |
| Query or insert into Delta tables | The Delta catalog. |
| Create a DuckLake managed by this app | A DuckLake catalog and a storage bucket. |

## Create an instance

1. Install Duckling from App Hub and open the app.
2. Choose **Create instance**, enter a name and select CPU and memory. New instances
   start at **256 MB**, the smallest size allowed. When a query needs more memory, the
   instance grows on its own, up to four times its size. Optionally enable auto-stop
   when idle.
3. Wait until the instance is ready, then choose it as the engine in Tangram SQL.
4. Run a connection check:

   ```sql
   SELECT 1 AS connected;
   ```

You should get one row containing `1`. An instance supplies compute; creating one
does not create an Iceberg, Delta or DuckLake database.

## Use Iceberg or Delta tables

Install the corresponding catalog app first. Each Duckling instance reads tables
as its own service account, after Tangram checks your own data permissions. Ask a
workspace admin to grant the instance's service account access to the databases
and tables it needs. A permission error identifies the account and missing grant.

With an existing table, select the Duckling engine and run:

```sql
SELECT * FROM iceberg.sales.orders LIMIT 10;
-- Or, for a Delta table:
SELECT * FROM delta.sales.orders LIMIT 10;
```

Replace `sales.orders` with a table you can access. Duckling supports reading and
writing Iceberg tables; Delta support includes reads and `INSERT`.

## Create a DuckLake

1. Open **DuckLakes → Create DuckLake** in the app.
2. Enter a name and select or create a storage bucket.
3. In Tangram SQL, create a catalog connected to that DuckLake.
4. Select your Duckling instance as the engine and use the catalog name in SQL.

For a catalog named `ducklake`:

```sql
CREATE SCHEMA ducklake.hr;
CREATE TABLE ducklake.hr.people (name VARCHAR, age INTEGER);
INSERT INTO ducklake.hr.people VALUES ('Alex', 35);
CREATE VIEW ducklake.hr.employees AS SELECT * FROM ducklake.hr.people;
SELECT * FROM ducklake.hr.employees;
```

The final query returns the row you inserted.

## Manage an instance

Use **Start / Stop** on the instance page. Stopping ends running queries; start the
instance again when you need it. **Instance settings** controls compute sizing and
optional auto-stop.

After an app upgrade, a running instance keeps its old engine until it next starts or its
settings change. Stop and start it to move it to the new engine right away.

## Versions

| Component | Version |
|---|---|
| Engine | DuckDB 2.0.1 in a Rust server, with an embedded Sail for Delta updates, deletes and merges |
| Pre-installed extensions | `iceberg`, `delta`, `ducklake`, `httpfs`, `aws`, `azure`, `postgres`, `avro` |
| Delta Lake | DuckDB `delta` extension, against the Delta app's catalog (Delta Kernel 4.3.1) |

## Trademarks

Delta Lake is a trademark of LF Projects, LLC. Apache Iceberg is a trademark of the
Apache Software Foundation. PostgreSQL is a trademark of the PostgreSQL Community
Association of Canada.
