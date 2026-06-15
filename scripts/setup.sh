#!/bin/bash
rm -rf .venv

uv venv
source .venv/bin/activate

uv pip install -e .

docker-compose up -d --build

echo "Elasticsearch start..."
sleep 120
