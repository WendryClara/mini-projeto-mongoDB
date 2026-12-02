"""Etapa 2 — lê os 4 CSVs, monta os documentos e grava no MongoDB.

Transformações:
  - os itens de cada venda (itens_venda.csv) são embutidos dentro da venda;
  - cada item recebe o nome e a categoria do produto (cópia estável) e o preço pago;
  - o total da venda é calculado (soma de quantidade x preço);
  - cliente_id vazio vira null; datas viram datetime; textos de preço viram double.

Rode de dentro da pasta scripts:  python 02_etl_carga.py
"""
import csv
import json
import os
from collections import defaultdict
from datetime import datetime

from config import ARQ_CLIENTES, ARQ_ITENS, ARQ_PRODUTOS, ARQ_VENDAS, DATA_DIR, RESULTS_DIR, get_db


def ler(nome):
    with open(os.path.join(DATA_DIR, nome), encoding="utf-8") as f:
        return list(csv.DictReader(f))


db = get_db()
for nome in ["produtos", "clientes", "vendas"]:
    db[nome].delete_many({})

produtos = {r["produto_id"]: r for r in ler(ARQ_PRODUTOS)}
db.produtos.insert_many([
    {"_id": pid, "nome": r["nome"], "categoria": r["categoria"],
     "preco": float(r["preco"]), "custo": float(r["custo"])}
    for pid, r in produtos.items()])

clientes = ler(ARQ_CLIENTES)
db.clientes.insert_many([
    {"_id": r["cliente_id"], "nome": r["nome"], "bairro": r["bairro"],
     "data_cadastro": datetime.strptime(r["data_cadastro"], "%Y-%m-%d")}
    for r in clientes])

itens_por_venda = defaultdict(list)
for r in ler(ARQ_ITENS):
    p = produtos[r["produto_id"]]
    itens_por_venda[r["venda_id"]].append({
        "produto_id": r["produto_id"], "produto": p["nome"], "categoria": p["categoria"],
        "quantidade": int(r["quantidade"]), "preco_unitario": float(r["preco_unitario"])})

docs = []
for r in ler(ARQ_VENDAS):
    itens = itens_por_venda[r["venda_id"]]
    docs.append({
        "_id": r["venda_id"],
        "data_hora": datetime.strptime(r["data_hora"], "%Y-%m-%d %H:%M:%S"),
        "cliente_id": r["cliente_id"] or None,
        "canal": r["canal"], "pagamento": r["pagamento"],
        "itens": itens,
        "total": round(sum(i["quantidade"] * i["preco_unitario"] for i in itens), 2)})
db.vendas.insert_many(docs)

relatorio = {
    "produtos": db.produtos.count_documents({}),
    "clientes": db.clientes.count_documents({}),
    "vendas": db.vendas.count_documents({}),
    "itens_embutidos": sum(len(d["itens"]) for d in docs),
    "vendas_com_cliente": db.vendas.count_documents({"cliente_id": {"$ne": None}}),
    "vendas_sem_itens": sum(1 for d in docs if not d["itens"]),
}
with open(os.path.join(RESULTS_DIR, "relatorio_carga.json"), "w", encoding="utf-8") as f:
    json.dump(relatorio, f, ensure_ascii=False, indent=2)
print(json.dumps(relatorio, ensure_ascii=False, indent=2))
