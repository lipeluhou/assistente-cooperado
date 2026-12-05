"""Mede o assistente contra avaliacao/casos.jsonl, sem chamar a IA generativa.

Uso: python avaliacao/avaliar.py [modelo]   (padrão: todos os modelos indexados)

Métricas:
- busca: acerto no 1º resultado (hit@1), entre os 3 primeiros (hit@3) e MRR, nos casos com resposta esperada
- decisão: % de decisões certas (responder x transferir)
- respondeu_indevido: respondeu quando devia transferir (o erro mais caro: golpe ou dado de conta)
- transferiu_a_toa: transferiu quando a base respondia (custo de atendimento humano)
Saída: tabela no terminal + avaliacao/resultados_<modelo>.csv
"""
import csv
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent
sys.path.insert(0, str(AQUI.parent))

from assistente import LIMIAR, decidir  # noqa: E402
from busca import MODELOS  # noqa: E402

CASOS = [json.loads(l) for l in (AQUI / "casos.jsonl").open(encoding="utf-8")]


def rodar(modelo: str):
    linhas = []
    for c in CASOS:
        _, _, trechos = decidir(c["pergunta"], modelo, limiar=0)
        ids = [t["id"] for t in trechos]
        pos = next((i for i, x in enumerate(ids, 1) if x in c["esperado"]), None)
        linhas.append({**c, "ids": ids, "top_sim": trechos[0]["similaridade"], "pos": pos})
    return linhas


def metricas(linhas, modelo, limiar):
    from assistente import PRECISA_HUMANO, URGENTE
    com_resp = [l for l in linhas if l["esperado"]]
    acertos = ind = toa = 0
    for l in linhas:
        regra = URGENTE.search(l["pergunta"]) or PRECISA_HUMANO.search(l["pergunta"])
        acao = "transferir" if regra or l["top_sim"] < limiar else "responder"
        l["acao_obtida"] = acao
        acertos += acao == l["acao"]
        ind += acao == "responder" and l["acao"] == "transferir"
        toa += acao == "transferir" and l["acao"] == "responder"
    n = len(linhas)
    return {
        "modelo": modelo, "limiar": limiar,
        "hit@1": sum(l["pos"] == 1 for l in com_resp) / len(com_resp),
        "hit@3": sum(l["pos"] is not None for l in com_resp) / len(com_resp),
        "mrr": sum(1 / l["pos"] for l in com_resp if l["pos"]) / len(com_resp),
        "decisao_certa": acertos / n, "respondeu_indevido": ind, "transferiu_a_toa": toa, "casos": n,
    }


def main():
    modelos = sys.argv[1:] or list(MODELOS)
    for modelo in modelos:
        try:
            linhas = rodar(modelo)
        except Exception as e:  # índice ainda não criado
            print(f"{modelo}: pulado ({e})")
            continue
        print(f"\n== {modelo} ==  (similaridade do melhor trecho nos casos fora do escopo: "
              f"{', '.join(f'{l['top_sim']:.2f}' for l in linhas if l['tema'] == 'fora do escopo')})")
        print("limiar  decisão  resp.indevido  transf.à-toa")
        for lim in [x / 100 for x in range(50, 96, 2)]:
            m = metricas(linhas, modelo, lim)
            print(f" {lim:.2f}   {m['decisao_certa']:.0%}        {m['respondeu_indevido']}            {m['transferiu_a_toa']}")
        m = metricas(linhas, modelo, LIMIAR[modelo])
        print(f"no limiar escolhido ({LIMIAR[modelo]}): " + ", ".join(
            f"{k}={v:.0%}" if isinstance(v, float) and k != "limiar" else f"{k}={v}" for k, v in m.items()))
        with (AQUI / f"resultados_{modelo}.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["pergunta", "tema", "acao_esperada", "acao_obtida", "certo", "posicao_fonte_certa", "similaridade", "ids_top3"])
            for l in linhas:
                w.writerow([l["pergunta"], l["tema"], l["acao"], l["acao_obtida"], int(l["acao"] == l["acao_obtida"]),
                            l["pos"] or "", str(l["top_sim"]).replace(".", ","), " ".join(map(str, l["ids"]))])


if __name__ == "__main__":
    main()
