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

## If something is missing

- **Authentication fails:** check that the PAT is valid and belongs to a user with access
  to this workspace. Replace the `token` secret when the PAT expires.
- **A catalog or table is missing:** check visibility and permissions for the PAT's user
  in Databricks.
- **No warehouses appear:** check that the same user can list the workspace's SQL warehouses.
- **Endpoint is rejected:** enter the workspace URL, rather than an account-console URL
  or a URL ending in a REST API path.
