.PHONY: help setup sim stream-kafka consume deconflict load dbt train predict pipeline clean
help:
	@echo "setup        - install python deps"
	@echo "sim          - simulate drone telemetry + incidents WITHOUT Kafka -> data/raw"
	@echo "stream-kafka - run Kafka producer (needs a broker up)"
	@echo "consume      - run Kafka consumer -> data/raw"
	@echo "deconflict   - Spark job: detect + resolve 3D route conflicts"
	@echo "load         - load raw parquet into DuckDB warehouse"
	@echo "dbt          - build + test dbt models"
	@echo "train        - fine-tune YOUR incident-classifier LLM"
	@echo "predict      - classify incidents + generate flight briefings -> warehouse"
	@echo "pipeline     - sim -> deconflict -> load -> dbt -> predict"
	@echo "clean        - remove generated artifacts"
setup:
	pip install -r requirements.txt
sim:
	python simulation/simulate_stream.py
stream-kafka:
	python simulation/producer.py
consume:
	python simulation/consumer.py
deconflict:
	python spark/deconflict.py
load:
	python ingestion/load_to_warehouse.py
dbt:
	cd dbt && DBT_PROFILES_DIR=$$(pwd) dbt run && DBT_PROFILES_DIR=$$(pwd) dbt test
train:
	python ml/train_incident_classifier.py
predict:
	python ml/predict.py
pipeline: sim deconflict load dbt predict
	@echo "SkyLane pipeline complete -> warehouse/skylane.duckdb"
clean:
	rm -rf data/raw/* warehouse/* ml/model/incident-classifier dbt/target
