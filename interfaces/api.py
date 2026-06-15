from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import yaml
import json
from rag.core import TinyRAG

with open("config/config.yaml") as f:
    cfg = yaml.safe_load(f)
with open("config/prompts.yaml") as f:
    prm = yaml.safe_load(f)

app = FastAPI(title="TinyRAG API")
rag = TinyRAG(cfg, prm)


class QueryRequest(BaseModel):
    query: str
    type: str = "general"
    corpus: str = "small"
    mode: str = "safe"


@app.post("/rag")
def run_query(req: QueryRequest):
    return rag.query(req.query, req.type, req.corpus, req.mode)


@app.get("/memory")
def get_memory():
    with open(cfg['memory']['file'], 'r') as f:
        return json.load(f)
