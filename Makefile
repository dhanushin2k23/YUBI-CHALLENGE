run:
	docker build -t yubi-bond . && docker run --rm yubi-bond
local:
	pip install -r requirements.txt && PYTHONPATH=src python -m pytest -q && PYTHONPATH=src python -m bondpricer.cli data/sample_bonds.json && PYTHONPATH=src python -m bondpricer.benchmark
