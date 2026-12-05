# Snowflake connector

Connect a Snowflake account to Tangram to discover its databases, schemas, tables,
views and warehouses. Query the data through Tangram SQL and use an imported
warehouse as a SQL engine.

## Before you start

You need a Snowflake account identifier and a dedicated integration user with a
Programmatic Access Token (PAT). The current install configuration expects an
admin account; its role must also have `CREATE EXTERNAL VOLUME`.

An account administrator may need to prepare role grants, network policies and
PAT authentication policies. Follow the [authentication setup guide](#authentication-setup-overview)
for those steps before installing.

Instead of one shared user, each person can sign in with their own Snowflake login
(`authMode` = `oauth`); see [Per-user login (OAuth)](#per-user-login-oauth).

## Connect the account

Install the Snowflake connector from App Hub into your workspace and enter:

| Field | What to enter |
|---|---|
| `accountIdentifier` | Snowflake account identifier, such as `myorg-myaccount`. |
| `user` (secret) | The integration user's Snowflake **login name** (`LOGIN_NAME` in `DESCRIBE USER`), which can differ from the user's name. |
| `password` (secret) | That user's **PAT**, supplied in the password field. |
| `defaultRole` | Optional role to use for the connection. |
| `defaultWarehouse` | Optional default warehouse. |
| `defaultDatabase` / `defaultSchema` | Optional database and schema defaults. |
| `enableMaterializedViews` | `true` to import/manage materialized views; defaults to `false`. |

After import completes, check that the expected databases and warehouses appear in
the workspace. All upstream access uses the configured Snowflake account; Tangram
permissions determine which workspace users may use the imported resources.

## Query a table

1. In Tangram SQL, choose **Register catalog** and select the imported Snowflake
   database. Give the catalog a name, for example `snowflake_sales`.
2. Select the imported Snowflake warehouse as the SQL engine.
3. Run a query against an existing schema and table:

   ```sql
   SELECT * FROM snowflake_sales.public.orders LIMIT 10;
   ```

Replace the catalog, schema and table names with your own. You should get up to ten
rows from the Snowflake table.

## Read Snowflake Iceberg tables without a warehouse

### From DuckDB (Duckling)

Snowflake-managed Iceberg tables can be read from Duckling instances, without a Snowflake warehouse. Duckling reads
the table files directly through Snowflake's Iceberg catalog (Horizon). Tangram's row filters and column masks still
apply. Reads only.

- Shared-token mode: Tangram uses the access token (PAT) with the default role. The role needs `USAGE` on the
  database and schema and `SELECT` on the table.
- Per-user login: each person reads with their own Snowflake login and its role (Snowflake's catalog accepts the
  login as is). With `oauthRole` set, Tangram first asks the catalog for a token for that role.

### From ClickHouse, StarRocks, Trino, Sail and Spark

ClickHouse, StarRocks, Trino, Sail and Spark engines can read the same tables, also without a Snowflake warehouse. Row filters and column
masks apply. Reads only. Your Snowflake login or token never reaches these engines:

- ClickHouse: Tangram's SQL gateway asks Snowflake's catalog for the table and passes ClickHouse only the short-lived
  storage keys the catalog hands out for that table.
- StarRocks: for each query StarRocks gets a temporary catalog that points at the SQL gateway, which answers for that
  one table only and stops answering when the query ends.
- Trino: the cluster has one catalog that points at the SQL gateway and holds no credential; each query carries a
  short-lived pass for its own tables only.
- Sail and Spark: like StarRocks, each query gets a temporary catalog that points at the SQL gateway and is removed
  when the query ends. Sail needs Sail app 0.1.14 or later.

## Connect a PostgreSQL client

Under **Workspace → Compute → SQL Engines**, open **Connect** for the imported
Snowflake warehouse. Copy the PostgreSQL or JDBC connection details from the drawer;
they include the gateway host, port, engine database name, username and SSL mode.

Use a **Tangram personal access token as the password**. You can create one in the
Connect drawer. This is separate from the Snowflake PAT supplied when installing
the connector. The client speaks PostgreSQL to Tangram; the selected engine
executes Snowflake SQL.

## If the connection fails

- **PostgreSQL/JDBC client login:** check your Tangram personal access token and
  its expiry, use the username shown in **Connect**, and check your permission to
  use the engine.
- **Connector authentication to Snowflake:** check the integration user's Snowflake
  PAT, username, selected role and token expiry in the install configuration.
- **Network or policy rejection:** have a Snowflake admin check the integration user's
  network and authentication policies.
- **Missing databases or warehouses:** check the configured user's Snowflake privileges.
- **Tangram permission denied:** check the workspace user's engine and dataset access.

## Authentication Setup Overview

To connect Tangram with Snowflake, follow these steps:

1. **Decide which Snowflake user account Tangram will use**  
   (Ideally, create a dedicated service user for integration instead of using a personal account.)
2. **Grant the required privileges to this user**  
   The user or their active role must have the `CREATE EXTERNAL VOLUME` privilege.
3. **Log in as this user, activate the correct role, and generate a Programmatic Access Token (PAT)**
4. **Use this PAT in Tangram**  
   When setting up the Snowflake connector in Tangram, use the PAT as the password.

---

## Step 1: Create or Choose a Service User

It is recommended to use a dedicated **service user** for integrations like Tangram, rather than a personal user account.  
You can create a new user in Snowflake with:

```sql
CREATE USER tangram_service_user PASSWORD = '<service-user-password>';
```

---

## Step 2: Grant Required Privileges

Tangram requires the ability to **CREATE EXTERNAL VOLUME** in Snowflake.  
By default, only users with the **ACCOUNTADMIN** role have this global privilege.  
To use a different role, an ACCOUNTADMIN must grant the privilege to your custom role:

```sql
-- As ACCOUNTADMIN:
GRANT CREATE EXTERNAL VOLUME ON ACCOUNT TO ROLE <role_name>;
```

Replace `<role_name>` with your chosen role.  
Then assign this role to your service user:

```sql
GRANT ROLE <role_name> TO USER tangram_service_user;
ALTER USER tangram_service_user SET DEFAULT_ROLE = <role_name>;
```
For guidance on creating custom roles or modifying privileges, see the [Snowflake documentation on creating custom roles](https://docs.snowflake.com/en/user-guide/security-access-control-configure#creating-custom-roles).

---

## Step 3: Generate a Programmatic Access Token (PAT)

Log in as the Tangram service user (or whichever user Tangram will use), activate the correct role, and generate a PAT following [Snowflake’s instructions](https://docs.snowflake.com/en/user-guide/programmatic-access-tokens#generating-a-programmatic-access-token).

> **Note:**  
> The PAT should be generated by the **exact user account** and with the **role** Tangram will use to connect.  
> The user/role must have all required privileges before generating the PAT.

---

## Step 4: PAT Prerequisites and Security

Make sure all [PAT prerequisites](https://docs.snowflake.com/en/user-guide/programmatic-access-tokens#prerequisites) are met:

- **Network policy requirements:**  
  Your user or account must be covered by a network policy that allows access from the IP address(es) where PATs are generated and used.

  To assign an existing network policy to your account:
  ```sql
  ALTER ACCOUNT SET NETWORK_POLICY = my_network_policy;
  ```

  Or to a specific user:
  ```sql
  ALTER USER tangram_service_user SET NETWORK_POLICY = my_network_policy;
  ```

  [Read more about network policies in Snowflake.](https://docs.snowflake.com/en/user-guide/network-policies-intro)

- **Authentication policy requirements:**  
  Your account's authentication policy may restrict PAT usage. If so, ensure `'PROGRAMMATIC_ACCESS_TOKEN'` is included in permitted authentication methods.

  **Example:**
  ```sql
  ALTER AUTHENTICATION POLICY my_auth_policy
    SET AUTHENTICATION_METHODS = ('OAUTH', 'PASSWORD', 'PROGRAMMATIC_ACCESS_TOKEN');
  ```

**Security tips:**
- Store PATs securely and rotate them as per organizational policies.
- Never expose PATs in code repositories or logs.

---

## Using PATs in Tangram

When configuring the Snowflake connector in Tangram, supply the **PAT in the password field** (not your Snowflake login password).

---

## Per-user login (OAuth)

Instead of one shared user, each person can connect their own Snowflake login. Queries then run in Snowflake as
that person, with their own roles and grants. Scheduled flows run as the person who published them.

1. As ACCOUNTADMIN, create an OAuth integration. Use the redirect URI shown under Sign-in in the app's settings in
   Tangram (it ends in `/api/core/v1/connector-oauth/callback/com.snowflake/snowflake`):

   ```sql
   CREATE SECURITY INTEGRATION TANGRAM_OAUTH
     TYPE = OAUTH
     ENABLED = TRUE
     OAUTH_CLIENT = CUSTOM
     OAUTH_CLIENT_TYPE = 'CONFIDENTIAL'
     OAUTH_REDIRECT_URI = 'https://<your-tangram>/api/core/v1/connector-oauth/callback/com.snowflake/snowflake'
     OAUTH_ENFORCE_PKCE = TRUE
     OAUTH_ISSUE_REFRESH_TOKENS = TRUE
     OAUTH_REFRESH_TOKEN_VALIDITY = 7776000
     OAUTH_USE_SECONDARY_ROLES = IMPLICIT;
   SELECT SYSTEM$SHOW_OAUTH_CLIENT_SECRETS('TANGRAM_OAUTH');
   ```

   For a local `http://localhost` Tangram add `OAUTH_ALLOW_NON_TLS_REDIRECT_URI = TRUE`.
   Upgrading an install whose integration still points at the older `.../engine-oauth/callback/...` URI: run
   `ALTER SECURITY INTEGRATION TANGRAM_OAUTH SET OAUTH_REDIRECT_URI = '<the new URI>'` and have everyone reconnect.
2. In the app settings set `authMode` to `oauth` and leave the user/password empty. Under Sign-in, paste the
   client ID and secret from the query above (they stay with this install).
3. Each person opens Settings → Connections → Snowflake → Connect.

Good to know:

- Snowflake blocks ACCOUNTADMIN, ORGADMIN, GLOBALORGADMIN and SECURITYADMIN for OAuth logins. People whose
  default role is one of these must change it, or set `oauthRole`.
- A login lasts `OAUTH_REFRESH_TOKEN_VALIDITY` (at most 90 days). Tangram warns 7 days ahead; set
  `oauthRefreshTokenDays` to the same number of days.
- The catalog is imported with the sync user's login (by default the admin who installed the app; an admin can pick
  another person under Sign-in). It runs once that person connects, or when an admin clicks Sync catalog.
- Jobs with no person behind them (share links, app backends) need a shared login: an app admin connects it under
  Sign-in → Shared login for automation. Give it a least-privilege role. People never use it.
- Snowflake has no way to revoke an issued access token; disconnecting stops new ones. Lower
  `OAUTH_ACCESS_TOKEN_VALIDITY` (default 10 minutes) if that matters.
