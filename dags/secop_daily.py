"""Daily orchestrator for ingestion and downstream steps."""
from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG("secop_daily", start_date=datetime(2024, 1, 1), schedule="@daily", catchup=False,
         tags=["secop", "procurement"]) as dag:
    ingest = BashOperator(
        task_id="incremental_load", bash_command="python -m secopgraph.cli incremental"
    )
    transform = BashOperator(
        task_id="dbt_build", bash_command="dbt build --project-dir /opt/airflow/dbt"
    )
    graph = BashOperator(task_id="graph_load", bash_command="python -m secopgraph.cli graph")
    checks = BashOperator(task_id="quality_checks", bash_command="python -m secopgraph.cli checks")
    ingest >> transform >> graph >> checks
