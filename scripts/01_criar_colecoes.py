"""Etapa 1 — cria as coleções com validação ($jsonSchema).

MODELO DE DOCUMENTOS
  produtos { _id (ex.: "P14"), nome, categoria, preco, custo }
  clientes { _id (ex.: "C007"), nome, bairro, data_cadastro }
  vendas   { _id (ex.: "V000123"), data_hora, cliente_id (ou null), canal, pagamento,
             itens [ { produto_id, produto, categoria, quantidade, preco_unitario } ],
             total }

Por que os itens ficam EMBUTIDOS na venda?
  - Um item só existe dentro de uma venda e é sempre lido junto com ela.
  - Uma venda tem poucos itens (no máximo 4 produtos diferentes), então o documento não
    cresce sem limite.
  - Gravar o preço pago em cada item (preco_unitario) preserva o histórico: se o preço do
    produto mudar amanhã, as vendas antigas continuam corretas.
Por que `produtos` e `clientes` são coleções separadas (referência)?
  - São cadastros compartilhados por milhares de vendas. Alterar o bairro de um cliente ou
    o custo de um produto deve acontecer em um lugar só.
  - A venda guarda só o ID e busca o resto com $lookup quando precisa (custo na Q2,
    nome e bairro do cliente nas Q7 e Q8).

Rode de dentro da pasta scripts:  python 01_criar_colecoes.py
"""
from pymongo.errors import WriteError

from config import get_db

db = get_db()
for nome in ["produtos", "clientes", "vendas"]:
    db.drop_collection(nome)

db.create_collection("produtos", validator={"$jsonSchema": {
    "bsonType": "object",
    "required": ["_id", "nome", "categoria", "preco", "custo"],
    "properties": {
        "nome": {"bsonType": "string"},
        "categoria": {"enum": ["Sorvete", "Casquinha", "Picolé", "Açaí", "Milkshake", "Sundae", "Bebida"]},
        "preco": {"bsonType": "double", "minimum": 0},
        "custo": {"bsonType": "double", "minimum": 0}}}})

db.create_collection("clientes", validator={"$jsonSchema": {
    "bsonType": "object",
    "required": ["_id", "nome", "bairro"],
    "properties": {"nome": {"bsonType": "string"}, "bairro": {"bsonType": "string"},
                   "data_cadastro": {"bsonType": "date"}}}})

db.create_collection("vendas", validator={"$jsonSchema": {
    "bsonType": "object",
    "required": ["_id", "data_hora", "canal", "pagamento", "itens", "total"],
    "properties": {
        "data_hora": {"bsonType": "date"},
        "cliente_id": {"bsonType": ["string", "null"]},
        "canal": {"enum": ["balcão", "delivery", "app"]},
        "pagamento": {"enum": ["pix", "cartão de crédito", "cartão de débito", "dinheiro"]},
        "itens": {"bsonType": "array", "minItems": 1, "items": {
            "bsonType": "object",
            "required": ["produto_id", "quantidade", "preco_unitario"],
            "properties": {"quantidade": {"bsonType": "int", "minimum": 1},
                           "preco_unitario": {"bsonType": "double", "minimum": 0}}}},
        "total": {"bsonType": "double", "minimum": 0}}}})

print("Coleções criadas: produtos, clientes, vendas")

# Teste: o banco deve recusar uma venda com quantidade 0 e sem itens
from datetime import datetime
for descricao, doc in [
    ("quantidade zero", {"_id": "TESTE1", "data_hora": datetime(2025, 1, 1), "canal": "balcão",
                         "pagamento": "pix", "total": 5.0,
                         "itens": [{"produto_id": "P01", "quantidade": 0, "preco_unitario": 5.0}]}),
    ("venda sem itens", {"_id": "TESTE2", "data_hora": datetime(2025, 1, 1), "canal": "balcão",
                         "pagamento": "pix", "total": 0.0, "itens": []}),
]:
    try:
        db.vendas.insert_one(doc)
        print(f"ERRO: aceitou venda com {descricao}")
    except WriteError:
        print(f"OK: o MongoDB recusou venda com {descricao}")
