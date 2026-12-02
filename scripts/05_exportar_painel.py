"""Etapa 5 — exporta do MongoDB os números do painel web (painel-web/dados.js).

Para cada canal (todos, balcão, delivery, app) roda as mesmas agregações das perguntas
e grava o resultado. O painel só lê esse arquivo: não precisa de servidor nem de MongoDB.

Rode de dentro da pasta scripts:  python 05_exportar_painel.py
"""
import json
import os
from datetime import datetime

from config import BASE_DIR, get_db

db = get_db()
GELADOS = ["Sorvete", "Casquinha", "Picolé", "Milkshake", "Sundae"]
CORTE_SUMIDOS = datetime(2025, 11, 1)
VALOR_ITEM = {"$multiply": ["$itens.quantidade", "$itens.preco_unitario"]}


def r2(x):
    return round(x or 0, 2)


def numeros(filtro):
    m = [{"$match": filtro}] if filtro else []

    # indicadores gerais
    k = next(db.vendas.aggregate(m + [{"$group": {
        "_id": None, "vendas": {"$sum": 1}, "receita": {"$sum": "$total"},
        "com_cliente": {"$sum": {"$cond": [{"$ne": ["$cliente_id", None]}, 1, 0]}}}}]))

    # categorias (custo vem de produtos via $lookup)
    categorias = list(db.vendas.aggregate(m + [
        {"$unwind": "$itens"},
        {"$lookup": {"from": "produtos", "localField": "itens.produto_id", "foreignField": "_id", "as": "p"}},
        {"$unwind": "$p"},
        {"$group": {"_id": "$p.categoria", "receita": {"$sum": VALOR_ITEM},
                    "custo": {"$sum": {"$multiply": ["$itens.quantidade", "$p.custo"]}}}},
        {"$sort": {"receita": -1}}]))
    cats = [{"categoria": c["_id"], "receita": r2(c["receita"]), "lucro": r2(c["receita"] - c["custo"]),
             "margem": r2((c["receita"] - c["custo"]) / c["receita"] * 100)} for c in categorias]
    lucro = sum(c["lucro"] for c in cats)

    mensal = {r["_id"]: r for r in db.vendas.aggregate(m + [
        {"$unwind": "$itens"},
        {"$group": {"_id": {"$month": "$data_hora"},
                    "gelados": {"$sum": {"$cond": [{"$in": ["$itens.categoria", GELADOS]}, VALOR_ITEM, 0]}},
                    "outros": {"$sum": {"$cond": [{"$in": ["$itens.categoria", GELADOS]}, 0, VALOR_ITEM]}}}}])}

    produtos = [{"produto": r["_id"], "categoria": r["categoria"], "unidades": r["unidades"],
                 "receita": r2(r["receita"])} for r in db.vendas.aggregate(m + [
        {"$unwind": "$itens"},
        {"$group": {"_id": "$itens.produto", "categoria": {"$first": "$itens.categoria"},
                    "unidades": {"$sum": "$itens.quantidade"}, "receita": {"$sum": VALOR_ITEM}}}])]

    # matriz dia da semana (seg..dom) x hora (11h..22h)
    heat = [[0] * 12 for _ in range(7)]
    for r in db.vendas.aggregate(m + [{"$group": {
            "_id": {"d": {"$isoDayOfWeek": "$data_hora"}, "h": {"$hour": "$data_hora"}}, "n": {"$sum": 1}}}]):
        heat[r["_id"]["d"] - 1][r["_id"]["h"] - 11] = r["n"]

    pagamentos = [{"pagamento": r["_id"], "vendas": r["vendas"], "receita": r2(r["receita"])}
                  for r in db.vendas.aggregate(m + [
                      {"$group": {"_id": "$pagamento", "vendas": {"$sum": 1}, "receita": {"$sum": "$total"}}},
                      {"$sort": {"vendas": -1}}])]

    ident = [{"$match": {**filtro, "cliente_id": {"$ne": None}}}]
    bairros = [{"bairro": r["bairro"], "receita": r2(r["receita"]), "vendas": r["vendas"], "clientes": r["clientes"]}
               for r in db.vendas.aggregate(ident + [
                   {"$lookup": {"from": "clientes", "localField": "cliente_id", "foreignField": "_id", "as": "c"}},
                   {"$unwind": "$c"},
                   {"$group": {"_id": "$c.bairro", "receita": {"$sum": "$total"}, "vendas": {"$sum": 1},
                               "cl": {"$addToSet": "$cliente_id"}}},
                   {"$project": {"_id": 0, "bairro": "$_id", "receita": 1, "vendas": 1, "clientes": {"$size": "$cl"}}},
                   {"$sort": {"receita": -1}}])]

    clientes = [{"cliente": r["c"]["nome"], "bairro": r["c"]["bairro"], "compras": r["compras"],
                 "gasto": r2(r["gasto"])} for r in db.vendas.aggregate(ident + [
                     {"$group": {"_id": "$cliente_id", "compras": {"$sum": 1}, "gasto": {"$sum": "$total"}}},
                     {"$sort": {"gasto": -1}}, {"$limit": 10},
                     {"$lookup": {"from": "clientes", "localField": "_id", "foreignField": "_id", "as": "c"}},
                     {"$unwind": "$c"}])]

    combos = [{"par": r["_id"], "vendas": r["vendas"]} for r in db.vendas.aggregate([
        {"$match": {**filtro, "itens.1": {"$exists": True}}},
        {"$project": {"pares": {"$reduce": {
            "input": {"$range": [0, {"$size": "$itens"}]}, "initialValue": [],
            "in": {"$concatArrays": ["$$value", {"$map": {
                "input": {"$range": [{"$add": ["$$this", 1]}, {"$size": "$itens"}]}, "as": "j",
                "in": {"$sortArray": {"input": [{"$arrayElemAt": ["$itens.produto", "$$this"]},
                                                {"$arrayElemAt": ["$itens.produto", "$$j"]}], "sortBy": 1}}}}]}}}}},
        {"$unwind": "$pares"}, {"$group": {"_id": "$pares", "vendas": {"$sum": 1}}},
        {"$sort": {"vendas": -1}}, {"$limit": 8}])]

    fid = next(db.vendas.aggregate(ident + [
        {"$group": {"_id": "$cliente_id", "visitas": {"$sum": 1}, "ultima": {"$max": "$data_hora"}}},
        {"$facet": {
            "faixas": [{"$bucket": {"groupBy": "$visitas", "boundaries": [1, 2, 6, 16, 41, 100000],
                                    "output": {"clientes": {"$sum": 1}}}}],
            "sumidos": [{"$group": {"_id": None, "total": {"$sum": 1},
                                    "sumidos": {"$sum": {"$cond": [{"$lt": ["$ultima", CORTE_SUMIDOS]}, 1, 0]}}}}]}}]))
    nomes_faixas = {1: "1 visita", 2: "2 a 5", 6: "6 a 15", 16: "16 a 40", 41: "41 ou mais"}
    faixas = [{"faixa": nomes_faixas[f["_id"]], "clientes": f["clientes"]} for f in fid["faixas"]]

    return {
        "kpis": {"vendas": k["vendas"], "receita": r2(k["receita"]), "ticket": r2(k["receita"] / k["vendas"]),
                 "lucro": r2(lucro), "margem": r2(lucro / k["receita"] * 100),
                 "pct_identificadas": r2(k["com_cliente"] / k["vendas"] * 100)},
        "mensal": [{"mes": i, "gelados": r2(mensal.get(i, {}).get("gelados")),
                    "outros": r2(mensal.get(i, {}).get("outros"))} for i in range(1, 13)],
        "produtos": produtos, "categorias": cats, "heat": heat, "pagamentos": pagamentos,
        "bairros": bairros, "clientes": clientes, "combos": combos,
        "fidelidade": {"faixas": faixas, "total": fid["sumidos"][0]["total"] if fid["sumidos"] else 0,
                       "sumidos": fid["sumidos"][0]["sumidos"] if fid["sumidos"] else 0}}


saida = {"por_canal": {"todos": numeros({})}}
for canal in ["balcão", "delivery", "app"]:
    saida["por_canal"][canal] = numeros({"canal": canal})

# comparação entre canais (não depende do filtro)
saida["canais"] = [{"canal": r["_id"], "vendas": r["vendas"], "receita": r2(r["receita"]),
                    "ticket": r2(r["ticket"]), "itens": r2(r["itens"])} for r in db.vendas.aggregate([
    {"$group": {"_id": "$canal", "vendas": {"$sum": 1}, "receita": {"$sum": "$total"},
                "ticket": {"$avg": "$total"}, "itens": {"$avg": {"$size": "$itens"}}}},
    {"$sort": {"ticket": -1}}])]

pasta = os.path.join(BASE_DIR, "painel-web")
os.makedirs(pasta, exist_ok=True)
with open(os.path.join(pasta, "dados.js"), "w", encoding="utf-8") as f:
    f.write("// Gerado por scripts/05_exportar_painel.py a partir do MongoDB. Não editar à mão.\n")
    f.write("window.DADOS = " + json.dumps(saida, ensure_ascii=False, separators=(",", ":")) + ";\n")
print("painel-web/dados.js gravado:", os.path.getsize(os.path.join(pasta, "dados.js")) // 1024, "KB")
