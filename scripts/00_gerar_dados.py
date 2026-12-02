"""Etapa 0 — gera os dados fictícios da sorveteria (ano de 2025) em CSV.

Os dados são inventados, mas seguem padrões reais de negócio, para que as perguntas tenham
o que revelar:
  - verão vende bem mais que inverno (sorvete e picolé caem no frio; açaí cai menos);
  - fim de semana vende mais que dia útil;
  - picos no meio da tarde e no começo da noite;
  - delivery e app têm ticket maior que o balcão;
  - só parte das vendas tem cliente identificado, e uns poucos clientes compram muito.

A semente é fixa (SEED), então rodar de novo gera exatamente os mesmos arquivos.

Rode de dentro da pasta scripts:  python 00_gerar_dados.py
"""
import csv
import os
import random
from datetime import date, datetime, timedelta

from config import ARQ_CLIENTES, ARQ_ITENS, ARQ_PRODUTOS, ARQ_VENDAS, DATA_DIR

SEED = 2025
random.seed(SEED)

# (id, nome, categoria, preço, custo, popularidade)
PRODUTOS = [
    ("P01", "Bola de chocolate", "Sorvete", 6.0, 2.2, 10),
    ("P02", "Bola de morango", "Sorvete", 6.0, 2.0, 7),
    ("P03", "Bola de creme", "Sorvete", 6.0, 1.9, 8),
    ("P04", "Bola de flocos", "Sorvete", 6.5, 2.4, 6),
    ("P05", "Bola de coco", "Sorvete", 6.0, 2.1, 4),
    ("P06", "Bola de pistache", "Sorvete", 8.0, 3.5, 2),
    ("P07", "Casquinha simples", "Casquinha", 5.0, 1.8, 9),
    ("P08", "Casquinha dupla", "Casquinha", 8.5, 3.2, 5),
    ("P09", "Picolé de limão", "Picolé", 4.0, 1.2, 6),
    ("P10", "Picolé de uva", "Picolé", 4.0, 1.2, 5),
    ("P11", "Picolé de chocolate", "Picolé", 5.5, 2.0, 5),
    ("P12", "Picolé de leite ninho", "Picolé", 6.5, 2.6, 4),
    ("P13", "Açaí 300 ml", "Açaí", 14.0, 5.5, 8),
    ("P14", "Açaí 500 ml", "Açaí", 20.0, 8.0, 9),
    ("P15", "Açaí 700 ml", "Açaí", 27.0, 11.0, 4),
    ("P16", "Milkshake de chocolate", "Milkshake", 16.0, 5.5, 4),
    ("P17", "Milkshake de morango", "Milkshake", 16.0, 5.3, 3),
    ("P18", "Sundae com calda de chocolate", "Sundae", 12.0, 4.0, 4),
    ("P19", "Sundae de frutas vermelhas", "Sundae", 13.0, 4.8, 2),
    ("P20", "Água mineral", "Bebida", 4.0, 1.2, 6),
    ("P21", "Refrigerante lata", "Bebida", 6.0, 3.5, 5),
]
# Categorias que mais sofrem com o frio. Açaí e bebida sofrem pouco.
SENSIVEL_AO_CALOR = {"Sorvete": 1.0, "Casquinha": 1.0, "Picolé": 1.0, "Milkshake": 0.9,
                     "Sundae": 0.8, "Açaí": 0.35, "Bebida": 0.3}

# Fator de movimento por mês (jan = verão, jun/jul = inverno)
FATOR_MES = {1: 1.5, 2: 1.4, 3: 1.2, 4: 1.0, 5: 0.8, 6: 0.65, 7: 0.65, 8: 0.75,
             9: 0.9, 10: 1.1, 11: 1.3, 12: 1.6}
# Segunda = 0 ... domingo = 6
FATOR_DIA = {0: 0.8, 1: 0.8, 2: 0.9, 3: 1.0, 4: 1.3, 5: 1.7, 6: 1.6}
# Peso de cada hora de funcionamento (11h às 22h)
PESO_HORA = {11: 2, 12: 3, 13: 3, 14: 4, 15: 7, 16: 8, 17: 7, 18: 5, 19: 8, 20: 9, 21: 6, 22: 2}

CANAIS = [("balcão", 70), ("delivery", 20), ("app", 10)]
PAGAMENTOS = [("pix", 40), ("cartão de crédito", 25), ("cartão de débito", 15), ("dinheiro", 20)]
BAIRROS = [("Centro", 20), ("Boa Vista", 14), ("Jardim das Flores", 12), ("Vila Nova", 12),
           ("São José", 10), ("Alto da Serra", 8), ("Beira Rio", 7), ("Cidade Nova", 5)]
NOMES = ["Ana", "Bruno", "Carla", "Diego", "Elaine", "Fábio", "Gabriela", "Hugo", "Isabela", "João",
         "Karen", "Lucas", "Marina", "Nelson", "Olívia", "Paulo", "Rafaela", "Samuel", "Tatiane",
         "Vítor", "Yasmin", "Rodrigo", "Letícia", "Mateus", "Júlia", "Pedro", "Camila", "Felipe"]
SOBRENOMES = ["Silva", "Santos", "Oliveira", "Souza", "Lima", "Pereira", "Costa", "Ferreira",
              "Almeida", "Ribeiro", "Carvalho", "Gomes", "Martins", "Rocha", "Barbosa"]


def sorteio(opcoes):
    itens, pesos = zip(*opcoes)
    return random.choices(itens, weights=pesos)[0]


# ---- clientes ---------------------------------------------------------------------------
N_CLIENTES = 400
clientes = []
for i in range(1, N_CLIENTES + 1):
    nome = f"{random.choice(NOMES)} {random.choice(SOBRENOMES)}"
    cadastro = date(2025, 1, 1) + timedelta(days=random.randint(0, 330))
    clientes.append((f"C{i:03d}", nome, sorteio(BAIRROS), cadastro.isoformat()))
# Poucos clientes compram muito: peso de cada cliente segue uma curva que cai rápido
peso_cliente = [1 / (i ** 0.8) for i in range(1, N_CLIENTES + 1)]
random.shuffle(peso_cliente)

# ---- vendas e itens ---------------------------------------------------------------------
vendas, itens = [], []
n_venda = 0
dia = date(2025, 1, 1)
while dia <= date(2025, 12, 31):
    media = 42 * FATOR_MES[dia.month] * FATOR_DIA[dia.weekday()]
    n_dia = max(5, int(random.gauss(media, media * 0.12)))
    horas = random.choices(list(PESO_HORA), weights=list(PESO_HORA.values()), k=n_dia)
    for h in sorted(horas):
        n_venda += 1
        vid = f"V{n_venda:06d}"
        quando = datetime(dia.year, dia.month, dia.day, h, random.randint(0, 59), random.randint(0, 59))
        canal = sorteio(CANAIS)
        # 45% das vendas têm cliente identificado (delivery e app sempre têm)
        if canal != "balcão" or random.random() < 0.40:
            cli = random.choices(clientes, weights=peso_cliente)[0]
            # cliente só pode comprar depois de se cadastrar
            if cli[3] > dia.isoformat():
                cli = None
        else:
            cli = None
        pagamento = sorteio(PAGAMENTOS)

        # quantos produtos diferentes (delivery/app compram mais)
        n_prod = random.choices([1, 2, 3, 4], weights=[45, 33, 15, 7] if canal == "balcão" else [20, 35, 28, 17])[0]
        escolhidos = {}
        for _ in range(n_prod):
            pesos = []
            for p in PRODUTOS:
                sens = SENSIVEL_AO_CALOR[p[2]]
                fator_clima = 1 + (FATOR_MES[dia.month] - 1) * sens
                pesos.append(p[5] * fator_clima)
            p = random.choices(PRODUTOS, weights=pesos)[0]
            qtd = random.choices([1, 2, 3, 4], weights=[65, 25, 7, 3])[0]
            escolhidos[p[0]] = escolhidos.get(p[0], 0) + qtd  # produto repetido soma a quantidade
        for pid, qtd in escolhidos.items():
            preco = next(p[3] for p in PRODUTOS if p[0] == pid)
            itens.append((vid, pid, qtd, f"{preco:.2f}"))
        vendas.append((vid, quando.isoformat(sep=" "), cli[0] if cli else "", canal, pagamento))
    dia += timedelta(days=1)


def gravar(nome, cabecalho, linhas):
    with open(os.path.join(DATA_DIR, nome), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)
    print(f"{nome}: {len(linhas)} linhas")


gravar(ARQ_PRODUTOS, ["produto_id", "nome", "categoria", "preco", "custo"],
       [(p[0], p[1], p[2], f"{p[3]:.2f}", f"{p[4]:.2f}") for p in PRODUTOS])
gravar(ARQ_CLIENTES, ["cliente_id", "nome", "bairro", "data_cadastro"], clientes)
gravar(ARQ_VENDAS, ["venda_id", "data_hora", "cliente_id", "canal", "pagamento"], vendas)
gravar(ARQ_ITENS, ["venda_id", "produto_id", "quantidade", "preco_unitario"], itens)
