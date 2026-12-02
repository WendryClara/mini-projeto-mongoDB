"""Etapa 3 — 10 perguntas de negócio respondidas com aggregation pipelines.

Cada resposta é impressa e salva em resultados/qN_*.json.

Rode de dentro da pasta scripts:  python 03_questoes.py
"""
import json
import os
from datetime import datetime

from config import RESULTS_DIR, get_db

db = get_db()
NOMES_DIA = {1: "domingo", 2: "segunda", 3: "terça", 4: "quarta", 5: "quinta", 6: "sexta", 7: "sábado"}
# Referência: último dia dos dados é 31/12/2025; "sumido" = última compra antes de 01/11/2025
CORTE_SUMIDOS = datetime(2025, 11, 1)
GELADOS = ["Sorvete", "Casquinha", "Picolé", "Milkshake", "Sundae"]


def questao(numero, arquivo, pergunta, pipeline, colecao="vendas", pos=None):
    print(f"\n=== Q{numero}. {pergunta}")
    res = list(db[colecao].aggregate(pipeline))
    if pos:
        res = pos(res)
    for r in res:
        print("  ", r)
    with open(os.path.join(RESULTS_DIR, f"q{numero}_{arquivo}.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2, default=str)
    return res


# Q1 — Quais produtos mais vendem?
questao(1, "produtos_mais_vendidos", "Quais são os 8 produtos mais vendidos (em unidades)?", [
    {"$unwind": "$itens"},
    {"$group": {"_id": "$itens.produto", "unidades": {"$sum": "$itens.quantidade"},
                "receita": {"$sum": {"$multiply": ["$itens.quantidade", "$itens.preco_unitario"]}}}},
    {"$sort": {"unidades": -1}}, {"$limit": 8},
    {"$project": {"_id": 0, "produto": "$_id", "unidades": 1, "receita": {"$round": ["$receita", 2]}}}])

# Q2 — Quais categorias dão mais lucro? (custo vem de outra coleção: $lookup)
questao(2, "lucro_por_categoria", "Qual o lucro e a margem de cada categoria?", [
    {"$unwind": "$itens"},
    {"$lookup": {"from": "produtos", "localField": "itens.produto_id", "foreignField": "_id", "as": "p"}},
    {"$unwind": "$p"},
    {"$group": {"_id": "$p.categoria",
                "receita": {"$sum": {"$multiply": ["$itens.quantidade", "$itens.preco_unitario"]}},
                "custo": {"$sum": {"$multiply": ["$itens.quantidade", "$p.custo"]}}}},
    {"$project": {"_id": 0, "categoria": "$_id", "receita": {"$round": ["$receita", 2]},
                  "lucro": {"$round": [{"$subtract": ["$receita", "$custo"]}, 2]},
                  "margem_pct": {"$round": [{"$multiply": [
                      {"$divide": [{"$subtract": ["$receita", "$custo"]}, "$receita"]}, 100]}, 1]}}},
    {"$sort": {"lucro": -1}}])

# Q3 — Sazonalidade: como o faturamento varia ao longo do ano?
questao(3, "sazonalidade", "Como o faturamento muda mês a mês (gelados x açaí e bebidas)?", [
    {"$unwind": "$itens"},
    {"$group": {"_id": {"$month": "$data_hora"},
                "gelados": {"$sum": {"$cond": [{"$in": ["$itens.categoria", GELADOS]},
                                               {"$multiply": ["$itens.quantidade", "$itens.preco_unitario"]}, 0]}},
                "acai_e_bebidas": {"$sum": {"$cond": [{"$in": ["$itens.categoria", GELADOS]}, 0,
                                                      {"$multiply": ["$itens.quantidade", "$itens.preco_unitario"]}]}}}},
    {"$project": {"_id": 0, "mes": "$_id", "gelados": {"$round": ["$gelados", 0]},
                  "acai_e_bebidas": {"$round": ["$acai_e_bebidas", 0]},
                  "total": {"$round": [{"$add": ["$gelados", "$acai_e_bebidas"]}, 0]}}},
    {"$sort": {"mes": 1}}])

# Q4 — Quando a loja enche? (dia da semana e hora)
def traduzir_dias(res):
    for d in res[0]["por_dia"]:
        d["dia"] = NOMES_DIA[d.pop("_id")]
        d["receita"] = round(d["receita"], 2)
    for h in res[0]["por_hora"]:
        h["hora"] = h.pop("_id")
    return res


questao(4, "dias_e_horarios", "Quais os melhores dias da semana e os horários de pico?", [
    {"$facet": {
        "por_dia": [{"$group": {"_id": {"$dayOfWeek": "$data_hora"}, "vendas": {"$sum": 1},
                                "receita": {"$sum": "$total"}}},
                    {"$sort": {"vendas": -1}}],
        "por_hora": [{"$group": {"_id": {"$hour": "$data_hora"}, "vendas": {"$sum": 1}}},
                     {"$sort": {"vendas": -1}}, {"$limit": 5}]}}], pos=traduzir_dias)

# Q5 — Ticket médio por canal
questao(5, "ticket_por_canal", "Qual o ticket médio de cada canal de venda?", [
    {"$group": {"_id": "$canal", "vendas": {"$sum": 1}, "receita": {"$sum": "$total"},
                "ticket_medio": {"$avg": "$total"}, "itens_por_venda": {"$avg": {"$size": "$itens"}}}},
    {"$project": {"_id": 0, "canal": "$_id", "vendas": 1, "receita": {"$round": ["$receita", 2]},
                  "ticket_medio": {"$round": ["$ticket_medio", 2]},
                  "itens_por_venda": {"$round": ["$itens_por_venda", 2]}}},
    {"$sort": {"ticket_medio": -1}}])

# Q6 — Formas de pagamento
questao(6, "pagamentos", "Como os clientes pagam?", [
    {"$group": {"_id": "$pagamento", "vendas": {"$sum": 1}, "receita": {"$sum": "$total"}}},
    {"$setWindowFields": {"output": {"total_vendas": {"$sum": "$vendas", "window": {"documents": ["unbounded", "unbounded"]}}}}},
    {"$project": {"_id": 0, "pagamento": "$_id", "vendas": 1, "receita": {"$round": ["$receita", 2]},
                  "percentual": {"$round": [{"$multiply": [{"$divide": ["$vendas", "$total_vendas"]}, 100]}, 1]}}},
    {"$sort": {"vendas": -1}}])

# Q7 — Melhores clientes
questao(7, "melhores_clientes", "Quem são os 10 clientes que mais gastaram?", [
    {"$match": {"cliente_id": {"$ne": None}}},
    {"$group": {"_id": "$cliente_id", "compras": {"$sum": 1}, "gasto": {"$sum": "$total"}}},
    {"$sort": {"gasto": -1}}, {"$limit": 10},
    {"$lookup": {"from": "clientes", "localField": "_id", "foreignField": "_id", "as": "c"}},
    {"$unwind": "$c"},
    {"$project": {"_id": 0, "cliente": "$c.nome", "bairro": "$c.bairro", "compras": 1,
                  "gasto": {"$round": ["$gasto", 2]}}}])

# Q8 — Bairros
questao(8, "bairros", "De quais bairros vêm os clientes que mais compram?", [
    {"$match": {"cliente_id": {"$ne": None}}},
    {"$lookup": {"from": "clientes", "localField": "cliente_id", "foreignField": "_id", "as": "c"}},
    {"$unwind": "$c"},
    {"$group": {"_id": "$c.bairro", "receita": {"$sum": "$total"}, "vendas": {"$sum": 1},
                "clientes": {"$addToSet": "$cliente_id"}}},
    {"$project": {"_id": 0, "bairro": "$_id", "receita": {"$round": ["$receita", 2]}, "vendas": 1,
                  "clientes": {"$size": "$clientes"}}},
    {"$sort": {"receita": -1}}])

# Q9 — O que é comprado junto?
questao(9, "combos", "Quais pares de produtos aparecem juntos na mesma venda?", [
    {"$match": {"itens.1": {"$exists": True}}},
    {"$project": {"pares": {"$reduce": {
        "input": {"$range": [0, {"$size": "$itens"}]}, "initialValue": [],
        "in": {"$concatArrays": ["$$value", {"$map": {
            "input": {"$range": [{"$add": ["$$this", 1]}, {"$size": "$itens"}]}, "as": "j",
            "in": {"$sortArray": {"input": [{"$arrayElemAt": ["$itens.produto", "$$this"]},
                                            {"$arrayElemAt": ["$itens.produto", "$$j"]}], "sortBy": 1}}}}]}}}}},
    {"$unwind": "$pares"},
    {"$group": {"_id": "$pares", "vendas": {"$sum": 1}}},
    {"$sort": {"vendas": -1}}, {"$limit": 8},
    {"$project": {"_id": 0, "par": "$_id", "vendas": 1}}])

# Q10 — Fidelidade
questao(10, "fidelidade", "Os clientes identificados voltam? Quantos estão sumidos?", [
    {"$match": {"cliente_id": {"$ne": None}}},
    {"$group": {"_id": "$cliente_id", "visitas": {"$sum": 1}, "ultima": {"$max": "$data_hora"}}},
    {"$facet": {
        "faixas_de_visitas": [
            {"$bucket": {"groupBy": "$visitas", "boundaries": [1, 2, 6, 16, 41, 1000],
                         "default": "outro", "output": {"clientes": {"$sum": 1}}}}],
        "sumidos_ha_60_dias": [
            {"$group": {"_id": None,
                        "sumidos": {"$sum": {"$cond": [{"$lt": ["$ultima", CORTE_SUMIDOS]}, 1, 0]}},
                        "total": {"$sum": 1}}}]}}])
