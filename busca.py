"""Índice vetorial da base de conhecimento (ChromaDB + embeddings locais via fastembed).

Uso:
    python busca.py indexar [modelo]      # cria/recria o índice do modelo
    python busca.py "minha pergunta"      # mostra os 5 trechos mais próximos
"""
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

import chromadb
import numpy as np
from fastembed import TextEmbedding

RAIZ = Path(__file__).parent
FAQ = RAIZ / "dados" / "faq.jsonl"
MODELOS = {
    "minilm": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "e5": "intfloat/multilingual-e5-large",
}
MODELO_PADRAO = "e5"
# O ChromaDB no Windows não consegue reabrir o índice HNSW em pasta com acento no caminho.
# Nesse caso o índice vai para uma pasta só com ASCII (ou para CHROMA_DIR, se definido).
INDICES = Path(os.environ.get("CHROMA_DIR") or (
    RAIZ / "dados" if str(RAIZ).isascii()
    else Path(os.environ.get("LOCALAPPDATA", Path.home())) / "assistente-cooperado"))


@lru_cache(maxsize=None)
def _embedder(modelo: str) -> TextEmbedding:
    return TextEmbedding(MODELOS[modelo], cache_dir=str(RAIZ / ".modelos"))


def _vetores(textos, modelo, tipo):
    # O e5 foi treinado com prefixos diferentes para pergunta e documento.
    if modelo == "e5":
        textos = [f"{tipo}: {t}" for t in textos]
    return [v.tolist() for v in _embedder(modelo).embed(textos, batch_size=32)]


@lru_cache(maxsize=None)
def _colecao(modelo: str):
    cliente = chromadb.PersistentClient(path=str(INDICES / f"chroma_{modelo}"))
    return cliente.get_or_create_collection(f"faq_{modelo}", metadata={"hnsw:space": "cosine"})


def indexar(modelo: str = MODELO_PADRAO):
    docs = [json.loads(l) for l in FAQ.open(encoding="utf-8")]
    cliente = chromadb.PersistentClient(path=str(INDICES / f"chroma_{modelo}"))
    try:
        cliente.delete_collection(f"faq_{modelo}")
    except Exception:
        pass
    _colecao.cache_clear()
    col = _colecao(modelo)
    # Um documento por pergunta oficial: a pergunta vai junto da resposta para o vetor pegar os dois.
    textos = [f"{d['pergunta']}\n{d['resposta']}" for d in docs]
    # Guarda os vetores em disco: recriar o índice não precisa recalcular (o e5 leva minutos na CPU).
    cache = RAIZ / "dados" / f"vetores_{modelo}.npy"
    if cache.exists() and len(np.load(cache)) == len(textos):
        vetores = np.load(cache).tolist()
    else:
        vetores = _vetores(textos, modelo, "passage")
        np.save(cache, np.array(vetores, dtype=np.float32))
    for i in range(0, len(docs), 500):
        lote = docs[i:i + 500]
        col.add(
            ids=[str(d["id"]) for d in lote],
            embeddings=vetores[i:i + 500],
            documents=textos[i:i + 500],
            metadatas=[{k: d[k] for k in ("pergunta", "categoria", "subcategoria", "url")} for d in lote],
        )
    print(f"{col.count()} documentos indexados com {MODELOS[modelo]}")


def buscar(pergunta: str, k: int = 5, modelo: str = MODELO_PADRAO):
    """Devolve os k trechos mais próximos, com similaridade de 0 a 1 (1 = idêntico)."""
    r = _colecao(modelo).query(query_embeddings=_vetores([pergunta], modelo, "query"), n_results=k)
    return [
        {"id": int(i), "similaridade": round(1 - dist, 4), "texto": doc, **meta}
        for i, dist, doc, meta in zip(r["ids"][0], r["distances"][0], r["documents"][0], r["metadatas"][0])
    ]


if __name__ == "__main__":
    if sys.argv[1:2] == ["indexar"]:
        indexar(sys.argv[2] if len(sys.argv) > 2 else MODELO_PADRAO)
    else:
        for h in buscar(" ".join(sys.argv[1:])):
            print(f"{h['similaridade']:.3f}  [{h['id']}] {h['pergunta']}  ({h['categoria']})")
