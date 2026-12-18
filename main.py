import os

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .gateway import Denied, Gateway
from .ledger import Ledger

app = FastAPI(title="LLM control plane with RAG")
gateway = Gateway(ledger=Ledger(os.getenv("LEDGER_PATH", "ledger.db")))


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    model: str = "local-extractive"


def run(fn, *args):
    try:
        return fn(*args)
    except Denied as e:
        raise HTTPException(e.status, e.reason)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/ask")
def ask(body: Question, x_api_key: str = Header("")):
    return run(gateway.ask, x_api_key, body.question, body.model)


@app.get("/v1/usage")
def usage(x_api_key: str = Header("")):
    return run(gateway.usage, x_api_key)
