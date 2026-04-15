.PHONY: install dev test lint run docker-run

install:
	python -m pip install -r requirements.txt

dev:
	python -m pip install -r requirements-dev.txt

test:
	pytest

lint:
	ruff check .

run:
	uvicorn app:app --reload --port 8002

docker-run:
	docker build -t oauth-integration-dashboard . && docker run --rm -p 8000:8000 oauth-integration-dashboard
