.PHONY: install run docker-build docker-up docker-down docker-logs

install:
	pip install -r requirements.txt

run:
	python -m bot.main

docker-build:
	docker compose build

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f bot
