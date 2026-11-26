"""Mounts the Tangram deploy API on the api-server at /tangram."""

from airflow.plugins_manager import AirflowPlugin

from tangram_airflow.deploy_api import app


class TangramDeployPlugin(AirflowPlugin):
    name = "tangram_deploy"
    fastapi_apps = [{"app": app, "url_prefix": "/tangram", "name": "Tangram deploy API"}]
