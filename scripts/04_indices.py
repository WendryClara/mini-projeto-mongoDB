"""Etapa 4 — índices e prova de ganho com explain("executionStats").

Consulta de teste: todas as compras de um cliente, da mais recente para a mais antiga
(é o que um sistema faria para mostrar o histórico do cliente).

Rode de dentro da pasta scripts:  python 04_indices.py
"""
from config import get_db

db = get_db()
db.vendas.drop_indexes()
CLIENTE = db.vendas.find_one({"cliente_id": {"$ne": None}})["cliente_id"]


def medir(rotulo, hint=None):
    cur = db.vendas.find({"cliente_id": CLIENTE}).sort("data_hora", -1)
    if hint:
        cur = cur.hint(hint)
    s = cur.explain()["executionStats"]
    print(f"{rotulo:<34} documentos examinados: {s['totalDocsExamined']:>6} | "
          f"retornados: {s['nReturned']:>4} | tempo: {s['executionTimeMillis']} ms")


medir("Sem índice (COLLSCAN)", hint={"$natural": 1})

db.vendas.create_index([("cliente_id", 1), ("data_hora", -1)], name="cliente_data")
db.vendas.create_index([("data_hora", 1)], name="data")
db.vendas.create_index([("itens.produto_id", 1)], name="produto_multikey")
db.vendas.create_index([("canal", 1), ("data_hora", -1)], name="canal_data")

medir("Com índice {cliente_id, data_hora}")
print("\nÍndices criados:", [i["name"] for i in db.vendas.list_indexes()])
