"""
Airflow DAG orchestrating the SkyLane defense ISR + resupply pipeline.

Flow:  simulate -> deconflict -> load_warehouse -> dbt_run -> dbt_test -> ml_predict

In production, `simulate` would be replaced by a Kafka consumer landing live
telemetry; the rest is unchanged.

Setup:
  export AIRFLOW_HOME=$(pwd)/airflow
  export PROJECT_ROOT=$(pwd)
  airflow db init
  airflow dags test skylane_pipeline $(date +%Y-%m-%d)
"""
from datetime import datetime, timedelta
import os
from airflow import DAG
from airflow.operators.bash import BashOperator

ROOT = os.environ.get("PROJECT_ROOT",
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
ENV = f"cd {ROOT} && PYTHONPATH={ROOT}"

default_args = {"owner": "uas-ops", "retries": 1, "retry_delay": timedelta(minutes=2)}

with DAG(
    dag_id="skylane_pipeline",
    default_args=default_args,
    description="Defense ISR + resupply: 3D route deconfliction, warehouse, and your own LLM briefings",
    schedule="*/30 * * * *",       # every 30 min (near-real-time batch)
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["defense", "uas", "kafka", "spark", "dbt", "duckdb", "llm"],
) as dag:

    simulate = BashOperator(task_id="simulate",
        bash_command=f"{ENV} python simulation/simulate_stream.py")
    deconflict = BashOperator(task_id="deconflict",
        bash_command=f"{ENV} python spark/deconflict.py")
    load_warehouse = BashOperator(task_id="load_warehouse",
        bash_command=f"{ENV} python ingestion/load_to_warehouse.py")
    dbt_run = BashOperator(task_id="dbt_run",
        bash_command=f"cd {ROOT}/dbt && DBT_PROFILES_DIR=$(pwd) dbt run")
    dbt_test = BashOperator(task_id="dbt_test",
        bash_command=f"cd {ROOT}/dbt && DBT_PROFILES_DIR=$(pwd) dbt test")
    ml_predict = BashOperator(task_id="ml_predict",
        bash_command=f"{ENV} python ml/predict.py")

    simulate >> deconflict >> load_warehouse >> dbt_run >> dbt_test >> ml_predict
