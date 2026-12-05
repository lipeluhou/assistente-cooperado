"""Assistente de atendimento: decide se responde ou transfere para um humano e monta a resposta.

Uso:
    python assistente.py "pergunta do cooperado"            # resposta gerada pelo Claude
    python assistente.py --extrativo "pergunta do cooperado" # sem IA generativa, custo zero
"""
import re
import shutil
import subprocess
import sys

from busca import MODELO_PADRAO, buscar

# Similaridade mínima do melhor trecho para responder. Escolhida em avaliacao/avaliar.py.
LIMIAR = {"e5": 0.86, "minilm": 0.60}

# Golpe ou fraude: o cooperado precisa de gente agora, mas já recebe a orientação oficial.
URGENTE = re.compile(
    r"golpe|fraude|clonad|roubad|furtad|n[ãa]o reconhe|senha|motoboy|central do banco|invadi|sequestr",
    re.I,
)
# Pedidos que dependem do sistema da cooperativa ou de uma pessoa.
PRECISA_HUMANO = re.compile(
    r"\bmeu saldo|\bsaldo d[ao] minha|\bminha conta (est[áa]|foi)|bloquead|segunda via|2[ªa] via|\bmeu boleto|\bminha fatura"
    r"|\bmeu extrato|atendente|falar com (algu[ée]m|uma pessoa|humano)|\bgerente",
    re.I,
)

PROMPT = """Você é o assistente virtual de atendimento de uma cooperativa de crédito.
Responda à pergunta do cooperado usando SOMENTE as fontes abaixo, que são perguntas frequentes oficiais do Banco Central.
- Português simples, frases curtas, no máximo 6 linhas.
- Cite a fonte usada no formato [1], [2].
- Se as fontes não respondem, diga apenas: "Não tenho essa informação, vou te passar para um atendente."
- Nunca peça senha, código ou dados do cartão. Nunca dê recomendação de investimento.

Fontes:
{fontes}

Pergunta do cooperado: {pergunta}"""


def decidir(pergunta: str, modelo: str = MODELO_PADRAO, limiar: float | None = None):
    """Só a decisão e a busca, sem gerar texto. Usado pela avaliação."""
    trechos = buscar(pergunta, k=3, modelo=modelo)
    limiar = LIMIAR[modelo] if limiar is None else limiar
    if URGENTE.search(pergunta):
        return "transferir", "possível golpe ou fraude: prioridade alta", trechos
    if PRECISA_HUMANO.search(pergunta):
        return "transferir", "precisa de dado da conta ou de um atendente", trechos
    if not trechos or trechos[0]["similaridade"] < limiar:
        return "transferir", "a base de conhecimento não cobre a pergunta", trechos
    return "responder", "", trechos


def _gerar_claude(pergunta: str, trechos) -> str:
    fontes = "\n\n".join(f"[{i}] {t['texto']}" for i, t in enumerate(trechos, 1))
    claude = shutil.which("claude")
    if not claude:
        raise RuntimeError("claude CLI não encontrado; use --extrativo")
    r = subprocess.run(
        [claude, "-p", "--model", "haiku"],
        input=PROMPT.format(fontes=fontes, pergunta=pergunta),
        capture_output=True, text=True, encoding="utf-8", timeout=180,
    )
    # O CLI às vezes sai com código 0 e a mensagem de erro no stdout (ex.: login expirado).
    if r.returncode != 0 or r.stdout.startswith("Failed to authenticate"):
        raise RuntimeError((r.stderr or r.stdout).strip() or "falha no claude CLI")
    return r.stdout.strip()


def atender(pergunta: str, extrativo: bool = False, modelo: str = MODELO_PADRAO) -> dict:
    acao, motivo, trechos = decidir(pergunta, modelo)
    # Em caso de golpe, além de transferir, já entrega a orientação oficial.
    usados = trechos if acao == "responder" or URGENTE.search(pergunta) else []

    def redigir(fontes):
        if not extrativo:
            try:
                return _gerar_claude(pergunta, fontes)
            except (RuntimeError, subprocess.TimeoutExpired):
                pass  # IA indisponível: devolve a resposta oficial mais próxima
        return fontes[0]["texto"].split("\n", 1)[1]

    if acao == "responder":
        texto = redigir(trechos)
    elif usados:
        orient = redigir(usados)
        texto = "Vou te passar agora para um atendente. Enquanto isso, a orientação oficial é esta:\n" + orient
    else:
        texto = "Vou te passar para um atendente, que consegue ver isso com você."
    return {
        "acao": acao,
        "motivo": motivo,
        "resposta": texto,
        "fontes": [{"n": i, "pergunta": t["pergunta"], "url": t["url"], "similaridade": t["similaridade"]}
                   for i, t in enumerate(usados, 1)],
    }


if __name__ == "__main__":
    args = sys.argv[1:]
    extr = "--extrativo" in args
    pergunta = " ".join(a for a in args if a != "--extrativo")
    r = atender(pergunta, extrativo=extr)
    print(f"[{r['acao']}] {r['motivo']}\n\n{r['resposta']}\n")
    for f in r["fontes"]:
        print(f"[{f['n']}] {f['pergunta']} ({f['similaridade']:.2f}) {f['url']}")
