# ClickHouse connector

Connect an existing ClickHouse instance to Tangram. The connector imports databases,
tables, views and column schemas into the workspace, and makes the instance available
as a SQL engine. Your data stays in ClickHouse.

## Before you start

You need a ClickHouse HTTP(S) endpoint reachable from Tangram and an account with admin
privileges on that instance. The connector uses the configured account to discover
resources; workspace users also need Tangram permissions to use the engine and its datasets.

## Connect your instance

1. Install the ClickHouse connector from App Hub into your workspace.
2. Enter the following settings and secrets in the install form:

   | Field | What to enter |
   |---|---|
   | `endpoint` | ClickHouse HTTP(S) URL, such as `https://example.clickhouse.cloud:8443`. |
   | `user` (secret) | ClickHouse username. |
   | `password` (secret) | That user's password. |

3. After resource import completes, check that your databases and tables appear in the
   workspace and that the ClickHouse engine appears under **Compute → SQL Engines**.
4. In Tangram SQL, create a catalog for the imported ClickHouse databases. Choose the
   ClickHouse engine in a SQL notebook and query a table through that catalog.

For example, if you name the catalog `clickhouse` and it contains `sales.orders`:

```sql
SELECT * FROM clickhouse.sales.orders LIMIT 10;
```

The result should show up to ten rows from your existing table. Replace the catalog,
database and table names with your own.

## Keep the catalog in sync

Tangram re-reads the instance on a schedule (every 10 minutes by default) and adds new
databases, tables and views, updates changed columns and comments, and removes dropped ones.
An app admin can click **Sync now** or change the schedule in the app's catalog sync
section. If a sync would remove most of the catalog at once (usually lost privileges),
the removals wait until an admin confirms them.

## If the connection fails

- **Cannot connect:** check the HTTP(S) URL, port and network access from Tangram.
- **Authentication fails:** check the `user` and `password` secrets.
- **Import fails or tables are missing:** check the configured account's privileges.
  Import and sync read `system.databases`, `system.tables`, `system.columns` and each
  table's schema. A table whose schema the account can't read is listed without columns
  and tried again later.
- **A workspace user is denied access:** check their engine and dataset permissions in Tangram.
