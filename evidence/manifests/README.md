# Evidence reports on Tangram

Build and host reports from SQL and Markdown in your Tangram workspace. You keep an
Evidence project in Git; Tangram loads a specific commit, installs its dependencies,
queries its data sources and publishes the built report.

## Before you start

Prepare an Evidence project at the root of a Git repository. It needs the usual
`package.json`, report pages and `sources/` directory, with scripts for
`npm run sources` and `npm run build`.

Have these details ready:

- Repository URL, branch and commit hash to publish.
- Git username and password or access token if the repository is private.
- Data-source connection settings for the SQL engine and catalogs the report uses.
  The builder supplies Tangram credentials; the app's service account needs access
  to the engine and datasets queried during the build.

## Publish your first report

1. Install Evidence from App Hub and open it in your workspace.
2. Open the **Load Evidence report** form. Enter a report name, the repository URL,
   branch and commit hash. Add Git credentials if needed.
3. Choose **Create**. The app loads the Git revision before creating the report,
   then starts its build automatically. If Git loading fails, the Create request
   shows an error and no report is created; correct the Git details and try again.
4. Open the report and follow its status:

   | Status | Meaning |
   |---|---|
   | Loading | The loaded project is being prepared for its build. |
   | Building | Dependencies, source queries and report pages are being built. |
   | Build Failed | A build step failed. Open the build logs. |

5. When deployment succeeds, the status tag disappears and the report is ready to
   view. Check that its charts and tables contain the expected data.

Reports show data collected during the build. Rebuild to refresh that data.

## Update a report

Push your changes to Git, then update the report's source branch and commit hash in
Tangram. Updating loads that revision and starts a new build. A rebuild on its own
uses the stored project sources; use the source-update flow to publish a new commit.

## Fix a Git loading error

Git loading happens during the Create or Update request, before the build starts.
If that request fails, check the repository URL, branch, commit hash and Git
credentials in the form, then retry. Git checkout errors do not appear in the
build logs. A failed checkout during Update does not publish the requested revision.

## Fix a failed build

Open the report's build logs to identify the failing step:

| Step | What to check |
|---|---|
| `npm install` | Project dependencies and package availability. |
| `npm run sources` | Data-source configuration, engine availability and the app account's data access. |
| `npm run build` | Markdown, SQL result references and Evidence component syntax. |

After correcting the cause, update the source revision or rebuild the report as
appropriate. For Evidence project syntax, see the [Evidence documentation](https://docs.evidence.dev/).
