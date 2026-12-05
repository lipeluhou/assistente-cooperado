"""Tela de demonstração do assistente.

Uso: .venv/Scripts/python -m uvicorn app:app --port 8830
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from assistente import atender

app = FastAPI(title="Assistente do Cooperado")


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=2, max_length=500)
    extrativo: bool = False


@app.post("/api/atender")
def api_atender(p: Pergunta):
    return atender(p.pergunta, extrativo=p.extrativo)


@app.get("/", response_class=HTMLResponse)
def tela():
    return (Path(__file__).parent / "tela.html").read_text(encoding="utf-8")
