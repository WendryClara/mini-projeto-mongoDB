# Sorveteria — entendendo o negócio com MongoDB

Mini-projeto de Tópicos Avançados de Banco de Dados. A ideia é a mesma do exemplo do professor (banco de cinema): guardar os dados no MongoDB e, a partir deles, **responder perguntas sobre o negócio**. Aqui o negócio é uma sorveteria, com vendas de 2025 no balcão, por delivery e por aplicativo.

> **Sobre os dados:** são **fictícios**, gerados por `scripts/00_gerar_dados.py` com semente fixa (rodar de novo produz os mesmos arquivos). Eles foram feitos para seguir padrões reais de uma sorveteria: mais venda no verão e no fim de semana, picos à tarde e à noite, ticket maior no delivery, poucos clientes responsáveis por muitas compras.

## O que o projeto faz

1. Gera os dados da sorveteria em 4 arquivos CSV (`data/`).
2. Cria as coleções no MongoDB com validação de esquema.
3. Carrega os dados, juntando os itens dentro de cada venda.
4. Responde 10 perguntas de negócio com *aggregation pipelines*.
5. Cria índices e mede o ganho de desempenho.
6. Exporta os resultados para um **painel web** (`painel-web/`) com gráficos e filtro por canal.

| Arquivo | Linhas | Conteúdo |
|---|---|---|
| `produtos.csv` | 21 | cardápio: nome, categoria, preço, custo |
| `clientes.csv` | 400 | nome, bairro, data de cadastro |
| `vendas.csv` | 18.720 | data e hora, cliente (opcional), canal, forma de pagamento |
| `itens_venda.csv` | 36.269 | produto, quantidade e preço pago em cada venda |

## Modelo de dados no MongoDB

```
produtos { _id, nome, categoria, preco, custo }
clientes { _id, nome, bairro, data_cadastro }
vendas   { _id, data_hora, cliente_id | null, canal, pagamento,
           itens [ { produto_id, produto, categoria, quantidade, preco_unitario } ],
           total }
```

**Itens embutidos na venda.** Um item só existe dentro de uma venda e é sempre lido junto com ela. Cada venda tem no máximo 4 itens, então o documento não cresce sem limite. O preço pago fica gravado no item, de modo que mudar o preço do cardápio não altera as vendas antigas.

**Produtos e clientes em coleções separadas (referência).** São cadastros usados por milhares de vendas. O custo do produto e o bairro do cliente ficam em um só lugar e são buscados com `$lookup` quando a pergunta precisa deles (Q2, Q7 e Q8).

**Validação.** As três coleções usam `$jsonSchema` (categorias e canais aceitos, quantidade mínima 1, venda com pelo menos um item). O script de criação testa isso: o MongoDB recusa uma venda com quantidade zero e uma venda sem itens.

## As 10 perguntas

Os resultados completos ficam em `resultados/qN_*.json`. Todos os números abaixo foram conferidos com um cálculo independente em pandas.

### Q1. Quais produtos mais vendem?
`$unwind` nos itens e `$group` por produto. Em unidades: **Bola de chocolate** (4.848), **Casquinha simples** (4.479) e **Açaí 500 ml** (4.182). Em dinheiro o quadro muda: o Açaí 500 ml fatura R$ 83.640, quase 3 vezes a Bola de chocolate (R$ 29.088).

### Q2. Qual categoria dá mais lucro?
`$unwind`, `$lookup` em `produtos` para trazer o custo e `$group` por categoria. O **açaí** lidera em lucro (R$ 110.201,50) por causa do volume, mas tem a segunda pior margem (60,0%). Milkshake tem a melhor margem (66,2%) e bebida a pior (54,0%).

### Q3. Como o faturamento varia ao longo do ano?
`$group` por `$month`, separando gelados (sorvete, casquinha, picolé, milkshake, sundae) de açaí e bebidas. O melhor mês é **dezembro** (R$ 61.506) e o pior é **junho** (R$ 25.527), uma queda de 58%. Os gelados caem 67% de janeiro a junho; açaí e bebidas caem só 40%, o que mostra que o açaí segura o inverno.

### Q4. Quais os melhores dias e horários?
`$facet` com `$dayOfWeek` e `$hour`. **Sábado e domingo concentram 40% das vendas.** Os horários de pico são **20h**, **16h** e **19h**. Segunda e terça são os dias mais fracos.

### Q5. Qual o ticket médio de cada canal?
`$group` por canal com `$avg`. App (R$ 32,71) e delivery (R$ 31,91) têm ticket cerca de 30% maior que o balcão (R$ 24,50), porque levam mais itens por venda (2,3 contra 1,8). Delivery e app juntos são 30% das vendas e 36% do faturamento.

### Q6. Como os clientes pagam?
`$group` por forma de pagamento e `$setWindowFields` para calcular o percentual. **Pix** é a forma mais usada (39,9%), seguido de cartão de crédito (25,0%), dinheiro (20,1%) e débito (15,0%).

### Q7. Quem são os melhores clientes?
`$match` nas vendas identificadas, `$group` por cliente e `$lookup` para trazer o nome. Os **10 maiores clientes** (2,5% dos 394 que compraram) respondem por **29% do que os clientes identificados gastaram**. O primeiro, João Gomes, fez 321 compras (R$ 9.384,50).

### Q8. De quais bairros vêm os clientes?
`$lookup` em `clientes` e `$group` por bairro. **Jardim das Flores** lidera em receita (R$ 30.552,50), seguido de Centro e Vila Nova. Alto da Serra e Cidade Nova têm poucos clientes e pouca receita, o que sugere onde divulgar mais.

### Q9. O que é comprado junto?
`$reduce` e `$map` geram todos os pares de produtos de cada venda, `$sortArray` padroniza a ordem do par e `$group` conta. O par mais frequente é **Bola de chocolate + Casquinha simples** (365 vendas). Os pares do topo são formados pelos produtos mais populares, então o combo reflete mais a popularidade de cada item do que uma afinidade especial entre eles.

### Q10. Os clientes voltam?
`$bucket` por número de visitas e `$facet` para contar quem sumiu. A faixa mais comum é de **6 a 15 visitas** (192 clientes); só 22 compraram uma vez. **21 dos 394 clientes (5,3%)** não compram há mais de 60 dias, uma lista pronta para uma campanha de reativação.

## Índices

Consulta de teste: histórico de compras de um cliente, da mais recente para a mais antiga.

| | Documentos examinados | Documentos retornados |
|---|---|---|
| Sem índice (`COLLSCAN`) | 18.720 | 137 |
| Com índice `{cliente_id, data_hora}` | 137 | 137 |

Índices criados: `{cliente_id, data_hora}` (composto), `{data_hora}`, `{canal, data_hora}` e `{itens.produto_id}` (*multikey*, porque indexa um campo dentro de um array).

## Painel web

Pasta `painel-web/`: um site estático (HTML, CSS e JavaScript puro, sem bibliotecas) que mostra as 10 perguntas em gráficos. Tem indicadores no topo, filtro por canal (todos, balcão, delivery, app), dicas ao passar o mouse e uma tabela com os números de cada gráfico.

O script `05_exportar_painel.py` roda as agregações no MongoDB, uma vez para cada canal, e grava o resultado em `painel-web/dados.js`. O site só lê esse arquivo, então **basta abrir o `index.html` no navegador**, sem servidor e sem MongoDB. Para publicar, qualquer hospedagem de site estático serve (Vercel, Netlify, GitHub Pages).

## Como rodar

Requisitos: Python 3 e MongoDB rodando em `localhost:27017`.

```
pip install -r requirements.txt
cd scripts
python 00_gerar_dados.py      # gera os CSVs (já vêm prontos em data/)
python 01_criar_colecoes.py   # coleções + validação
python 02_etl_carga.py        # carga
python 03_questoes.py         # as 10 perguntas
python 04_indices.py          # índices e explain
python 05_exportar_painel.py  # atualiza o painel-web/dados.js
```

No Windows, use `py` no lugar de `python`. Para usar outro servidor ou banco, defina `MONGO_URI` e `MONGO_DB`.
