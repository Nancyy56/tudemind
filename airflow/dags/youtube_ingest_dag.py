from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator

# Default arguments for the DAG
default_args = {
    "owner": "admin",
    "depends_on_past": False,
    "start_date": datetime(2023, 12, 24),  # Past date
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

# Define the DAG
dag = DAG(
    "youtube_ingest_dag",
    default_args=default_args,
    description="DAG to ingest YouTube transcripts",
    schedule="@daily",  # Run daily
    catchup=False,
)

# Task to run the ingest script
ingest_task = BashOperator(
    task_id="run_ingest",
    bash_command="cd {{ dag.parent_dir }} && {{ dag.parent_dir }}/.venv/bin/python scripts/ingest.py",
    dag=dag,
)

# You can add more tasks here, like search or other processing
