# Databricks connector

Connect a Databricks workspace to Tangram to discover Unity Catalog data and SQL
warehouses. The connector imports catalogs, schemas, tables, views and warehouse
metadata; the data remains in Databricks.

## Before you start

You need the workspace URL, a default Unity Catalog name, and a personal access token
(PAT) for a user with admin permissions on the target workspace. This connector uses
one configured token; it does not ask each Tangram user to connect a Databricks account.

## 1. Prepare the Databricks account

1. In the Databricks account console, open **Workspaces** and select the workspace.
2. Under **Permissions → Add permissions**, grant the integration user workspace access.
3. Sign in as that user. Open **User Settings → Developer → Access tokens → Manage**
   and generate a token. Copy it for the Tangram install secret.
4. Make sure the user can see the catalogs, tables and SQL warehouses you want to import.
   Record the token's expiry so it can be replaced before the connection stops working.

## 2. Configure Tangram

Install the Databricks connector into your workspace and provide:

| Field | What to enter |
|---|---|
| API endpoint | Your Databricks workspace URL, such as `https://example.azuredatabricks.net`. |
| `workspaceUrl` | The same workspace URL. |
| `defaultCatalog` | An existing Unity Catalog name. |
| `token` (secret) | The PAT from step 1. |

The API endpoint is required separately from `workspaceUrl`. Supported endpoint hosts
end in `.cloud.databricks.com`, `.azuredatabricks.net` or `.gcp.databricks.com`.

## 3. Check the connection

After resource import completes, check that the expected catalogs, schemas and tables
appear in the workspace. SQL warehouses should also appear as imported resources.
To query the data, create a Tangram SQL catalog for the imported Databricks data and
select an available engine that supports it.

## Query Unity Catalog tables from Tangram engines

Duckling, ClickHouse, StarRocks, Trino, Sail and Spark can read imported Unity Catalog
tables directly from storage, so no Databricks warehouse runs. Tangram grants, row
filters and column masks apply as for any other table.

| Table | Engines |
|---|---|
| Managed Iceberg | All of the above, through Unity Catalog's Iceberg REST catalog |
| Delta with UniForm (Iceberg reads) | All of the above; Duckling, ClickHouse, StarRocks, Sail, Spark and Trino read it as Delta |
| Plain Delta | All of the above, with Unity Catalog's temporary table credentials |

ClickHouse reads tables stored on S3 only, in every row above.

Unity Catalog only hands out storage access when all of these hold:

1. **External data access** is on for the metastore (Catalog Explorer → metastore
   details), and the token's user has `EXTERNAL USE SCHEMA` on the schema or catalog,
   for example ``GRANT EXTERNAL USE SCHEMA ON CATALOG main TO `user@example.com` ``.
2. The tables live in **your own cloud storage**. Tables on Databricks default storage
   (serverless workspaces' default catalog) can't be read outside Databricks; create the
   catalog with a managed location on your own bucket.
3. The table has no Databricks row filter or column mask (use Tangram's instead).

The token never reaches the engines: the SQL gateway keeps it and gives engines a
per-query catalog endpoint or short-lived storage credentials for one table.

## If something is missing

- **Authentication fails:** check that the PAT is valid and belongs to a user with access
  to this workspace. Replace the `token` secret when the PAT expires.
- **A catalog or table is missing:** check visibility and permissions for the PAT's user
  in Databricks.
- **No warehouses appear:** check that the same user can list the workspace's SQL warehouses.
- **Endpoint is rejected:** enter the workspace URL, rather than an account-console URL
  or a URL ending in a REST API path.
- **"cannot be accessed from outside of Databricks" or "EXTERNAL USE SCHEMA":** see the
  three conditions under "Query Unity Catalog tables from Tangram engines".
