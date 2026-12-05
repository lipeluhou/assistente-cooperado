"""Baixa as perguntas frequentes públicas do Banco Central e grava a base de conhecimento.

Uso: python coletar.py
Saída: dados/faq.jsonl (uma pergunta oficial por linha, com categoria e link)
"""
import html
import json
import re
from pathlib import Path

import requests

API = "https://www.bcb.gov.br/api/servico/faq"
SAIDA = Path(__file__).parent / "dados" / "faq.jsonl"


def limpar(texto_html: str) -> str:
    t = re.sub(r"<(br|/p|/li|/div)[^>]*>", "\n", texto_html or "", flags=re.I)
    t = re.sub(r"<li[^>]*>", "- ", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("​", "")
    return re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\xa0]+", " ", t)).strip()


def main():
    get = lambda rota: requests.get(f"{API}/{rota}", headers={"User-Agent": "Mozilla/5.0"}, timeout=60).json()["conteudo"]
    cats = {c["Id"]: c for c in get("categorias")}
    perguntas = get("perguntas")

    SAIDA.parent.mkdir(exist_ok=True)
    n = 0
    with SAIDA.open("w", encoding="utf-8") as f:
        for p in perguntas:
            resposta = limpar(p["Resposta"])
            if not resposta:
                continue
            sub = cats.get(p["SubcategoriaId"], {})
            cat = cats.get(sub.get("CategoriaId"), {})
            f.write(json.dumps({
                "id": p["Id"],
                "pergunta": p["Pergunta"].strip(),
                "resposta": resposta,
                "categoria": cat.get("TituloCategoria", ""),
                "subcategoria": sub.get("TituloCategoria", ""),
                "url": f"https://www.bcb.gov.br/meubc/faqs/p/{p['URLFAQ']}",
                "atualizado": p["Modified"],
            }, ensure_ascii=False) + "\n")
            n += 1
    print(f"{n} perguntas gravadas em {SAIDA}")


if __name__ == "__main__":
    main()
