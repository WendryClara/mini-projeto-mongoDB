import os
from pymongo import MongoClient

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "sorveteria")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESULTS_DIR = os.path.join(BASE_DIR, "resultados")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

ARQ_PRODUTOS = "produtos.csv"
ARQ_CLIENTES = "clientes.csv"
ARQ_VENDAS = "vendas.csv"
ARQ_ITENS = "itens_venda.csv"


def get_db():
    return MongoClient(MONGO_URI)[DB_NAME]
