# Tangram App Hub

App packages published to Tangram App Hub: managed SQL engines, table catalogs,
workflow tools and connectors to external services.

## Find an app

| You want to… | Apps and user guides |
|---|---|
| Run SQL or data jobs on Tangram-managed compute | [Sail](sail/manifests/README.md), [Spark](spark-operator/manifests/README.md), [Trino](trino/manifests/README.md), [StarRocks](starrocks/manifests/README.md), [Duckling](duckling/manifests/README.md) |
| Store shared lakehouse tables | [Iceberg](iceberg/manifests/README.md), [Delta Lake](delta/manifests/README.md) |
| Connect an existing database platform | [ClickHouse](clickhouse/manifests/README.md), [Databricks](databricks/manifests/README.md), [Snowflake](snowflake/manifests/README.md) |
| Schedule workflows, stream events or publish reports | [Airflow](airflow/manifests/README.md), [Kafka](kafka-operator/manifests/README.md), [Evidence](evidence/manifests/README.md) |
| Track ML experiments and models | [MLflow](mlflow/manifests/README.md) |
| Use Google Workspace | [Gmail](google/gmail/manifests/README.md), [Calendar](google/calendar/manifests/README.md), [Drive](google/drive/manifests/README.md), [Docs](google/docs/manifests/README.md), [Sheets](google/sheets/manifests/README.md), [Slides](google/slides/manifests/README.md) |
| Use Microsoft 365 | [Outlook](microsoft/outlook/manifests/README.md), [Teams](microsoft/teams/manifests/README.md), [Teams channels](microsoft/teams-channels/manifests/README.md), [OneDrive](microsoft/onedrive/manifests/README.md), [SharePoint](microsoft/sharepoint/manifests/README.md), [Excel](microsoft/excel/manifests/README.md) |
| Work with files, knowledge or code | [Box](box/manifests/README.md), [Confluence](confluence/manifests/README.md), [Notion](notion/manifests/README.md), [GitHub](github/manifests/README.md) |
| Connect CRM and finance tools | [Salesforce](salesforce/manifests/README.md), [HubSpot](hubspot/manifests/README.md), [QuickBooks](quickbooks/manifests/README.md), [Xero](xero/manifests/README.md), [Stripe](stripe/manifests/README.md) |
| Explore product analytics and operations | [Mixpanel](mixpanel/manifests/README.md), [Datadog](datadog/manifests/README.md), [PagerDuty](pagerduty/manifests/README.md) |

## Start using an app

Open App Hub in Tangram, select an app and install it into your workspace. Its user
guide lists the settings, credentials and permissions you need. Some connectors
also require an administrator to configure OAuth before users can connect accounts.

A **catalog** organizes databases and tables. A **SQL engine** supplies compute to
query them. For example, install Iceberg for tables and Sail for compute, create a
table and grant access to your account and the Sail service account. Then select
the Sail engine in a SQL notebook to query `iceberg.sales.orders`. The
[Iceberg](iceberg/manifests/README.md) and [Sail](sail/manifests/README.md) guides
walk through these steps.

## Work on app packages

Each app has its own directory with a `manifests/` Pkl project. Some packages also
contain libraries under `libs/`. These are package sources; the commands below
resolve dependencies and build an archive rather than installing a running app.

From this repository's root, resolve an app's manifest dependencies:

```bash
cd sail/manifests
pkl project resolve
```

From the repository root, build a reproducible app archive:

```bash
python3 scripts/build-app-archive.py sail sail.tar.gz
```

Replace `sail` with the app directory you want to package.
