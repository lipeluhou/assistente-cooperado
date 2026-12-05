# Assistente do Cooperado

Assistente de IA para o atendimento de uma cooperativa de crédito. Ele responde dúvidas com base nas 1.259 perguntas frequentes oficiais do Banco Central, sempre citando a fonte. Passa para um atendente quando a conversa envolve golpe, dado da conta do cooperado ou assunto que a base não cobre.

Projeto de portfólio, feito com dados públicos. Não tem ligação com nenhuma cooperativa.

## Como funciona

1. **Base de conhecimento** (`coletar.py`): baixa as perguntas e respostas da API pública de FAQ do Banco Central, limpa o HTML e guarda com categoria e link oficial.
2. **Busca semântica (RAG)** (`busca.py`): cada pergunta oficial vira um vetor (embeddings multilíngues rodando localmente com fastembed) e fica num banco vetorial ChromaDB. A dúvida do cooperado é comparada por similaridade de cosseno.
3. **Decisão** (`assistente.py`): antes de responder, o assistente decide se deve transferir.
   - Golpe ou fraude: transfere com prioridade alta e já entrega a orientação oficial (MED, BC Protege+).
   - Dado da conta (saldo, boleto, bloqueio) ou pedido de atendente: transfere.
   - Similaridade abaixo do limiar: a base não cobre, então transfere em vez de inventar.
4. **Resposta**: o Claude (modelo Haiku) escreve a resposta usando só os 3 trechos encontrados, com citação [1], [2]. Há também um modo sem IA generativa, que devolve a resposta oficial mais próxima, com custo zero.
5. **Tela de demonstração** (`app.py` + `tela.html`): FastAPI com uma conversa simples.

## Avaliação

`avaliacao/casos.jsonl` tem perguntas escritas do jeito que um cooperado escreveria, cada uma com a resposta oficial certa e a ação esperada (responder ou transferir). `avaliacao/avaliar.py` mede a busca e a decisão e grava um CSV para análise no Power BI ou no Excel.

### Resultados (52 casos)

| Modelo de embeddings | Fonte certa em 1º | Fonte certa entre as 3 primeiras | MRR | Decisão certa (responder ou transferir) | Respondeu quando devia transferir | Transferiu sem precisar |
|---|---|---|---|---|---|---|
| multilingual-e5-large, limiar 0,86 | 78% | 91% | 0,84 | 100% (52 de 52) | 0 | 0 |
| MiniLM-L12 multilíngue, limiar 0,60 | 51% | 58% | 0,54 | 77% | 0 | 12 |

O que os números mostram:

- O e5 encontra a resposta oficial certa entre as três primeiras em 91% das perguntas. O MiniLM, menor e mais rápido, fica em 58%. Por isso o e5 é o padrão.
- Com o e5, perguntas fora do assunto (investimento em ações, por exemplo) chegam a 0,83 de similaridade, enquanto as cobertas pela base passam de 0,86. A faixa segura para o limiar é estreita, entre 0,84 e 0,86. Acima de 0,88 o assistente começa a transferir perguntas que sabia responder.
- A primeira rodada errou uma decisão: respondeu "qual o saldo da minha conta?" em vez de transferir, porque a regra só reconhecia "meu saldo". A regra foi corrigida e o caso continua no conjunto de teste.
- O limiar foi escolhido olhando estes mesmos 52 casos, então os 100% são otimistas. O próximo passo é um segundo conjunto de perguntas, que não seja usado para calibrar.

## Como rodar

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python coletar.py
.venv\Scripts\python busca.py indexar e5
.venv\Scripts\python avaliacao\avaliar.py
.venv\Scripts\python assistente.py --extrativo "meu dinheiro na cooperativa tem garantia?"
.venv\Scripts\python -m uvicorn app:app --port 8830
```

A resposta gerada pelo Claude usa o `claude` CLI instalado e logado na máquina. Se ele não estiver disponível, o assistente devolve a resposta oficial mais próxima, sem IA generativa. Dá para forçar esse modo com `--extrativo` ou marcando "sem IA" na tela.

No Windows, o ChromaDB não reabre o índice quando o caminho da pasta tem acento. Nesse caso o índice é gravado em `%LOCALAPPDATA%\assistente-cooperado` (ou na pasta indicada em `CHROMA_DIR`).

## Tecnologias

Python, ChromaDB (banco vetorial), fastembed com `intfloat/multilingual-e5-large` e `paraphrase-multilingual-MiniLM-L12-v2`, Claude (Anthropic), FastAPI.
