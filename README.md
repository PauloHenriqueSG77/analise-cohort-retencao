# Cohort de retenção de clientes — Olist ツ

Projeto de **estudo** em análise de dados (em formação, sem senioridade):
agrupar os clientes do marketplace Olist pela **coorte** (mês da primeira
compra) e medir quantos voltam a comprar nos meses seguintes, para
responder:

> **Depois da primeira compra, o cliente volta? E as coortes novas retêm
> melhor que as antigas?**

![Heatmap de retenção por coorte e meses desde a primeira compra](results/heatmap.svg)

## Resultado em uma frase

Quase ninguém volta: a retenção no **mês 1 é de só 0,48%** (421 de
87.213 clientes elegíveis) e **nenhum mês depois do primeiro passa de
1%**. Não é problema de uma coorte ruim — é a base inteira, em todos os
meses de 2017 e 2018. O gargalo do negócio aqui não é atrair cliente
novo (as coortes crescem de 717 em jan/2017 para mais de 6 mil em
2018), é a **segunda compra**.

## Números conferidos

Recorte igual ao do projeto RFM: pedidos entregues com pagamento,
agrupados por `customer_unique_id`. Base de out/2016 a 29/08/2018.

| Indicador | Valor |
|---|---:|
| Pedidos entregues com pagamento | 96.477 |
| Clientes únicos (`customer_unique_id`) | 93.357 |
| Clientes com recompra (2+ pedidos) | 2.801 (3,00%) |
| Recompra em mês diferente do primeiro | 1.693 (1,81%) |
| Retenção mês 1 (agregada) | 0,48% (421 de 87.213) |
| Retenção mês 2 / mês 3 / mês 6 / mês 12 | 0,34% / 0,26% / 0,23% / 0,17% |
| Voltou alguma vez em até 6 meses | 1,75% (973 de 55.524) |
| Voltou alguma vez em até 12 meses | 3,01% (653 de 21.664) |

Os mesmos ativos por (coorte, idade) são calculados em **SQL**
(`sql/01_cohort.sql`, SQLite) e em **Pandas** (`src/cohort.py`); o
script compara célula a célula e falha se divergirem. Testes em
`tests/test_cohort.py` (4 testes: totais, censura, SQL × Pandas e
sanidade da retenção).

Detalhe que muda a leitura: dos 2.801 que recompram, **1.108 fazem a
segunda compra no mesmo mês** da primeira — por isso a retenção mensal
(1.693 clientes em mês diferente) é ainda menor que os 3,00% de
recompra total do RFM.

## Como ler o heatmap

- Linha = coorte (mês da primeira compra), coluna = meses depois dela.
- Mês 0 é 100% por definição: todo mundo comprou no mês em que entrou.
- **Célula vazia não é zero**: é coorte que ainda não teve tempo de
  chegar naquela idade até o fim da base (ago/2018). Tratar isso como
  zero é o erro clássico de cohort — fingiria que cliente novo "não
  retém" só porque a base acabou.
- A melhor retenção de mês 1 entre coortes grandes é out/2017, com
  0,72% — mesmo a "melhor" coorte perde 99,28% no mês seguinte. A
  maior coorte, nov/2017 (7.060 clientes, mês de Black Friday), retém
  0,57% no mês 1: aquisição forte, retenção igual às outras.
- Coortes de 2016 (262 e 1 cliente) ficam fora do gráfico por tamanho;
  estão nos CSVs de `results/`.

## Método

1. **Recorte**: `order_status = 'delivered'` e com pagamento registrado
   (1 pedido entregue sem pagamento fora, como no RFM).
2. **Cliente certo**: `customer_unique_id`, não `customer_id` — este
   muda a cada pedido e faria a retenção parecer zero sempre.
3. **Coorte e idade**: coorte = mês da primeira compra; idade = meses
   entre a coorte e cada compra. Cliente conta uma vez por mês em que
   comprou, mesmo com dois pedidos no mês.
4. **Retenção agregada por idade**: soma dos ativos dividida pela soma
   dos tamanhos só das coortes que já puderam ser observadas naquela
   idade (ponderada, sem misturar coorte censurada).
5. **Conferência**: SQL e Pandas calculam a matriz inteira; divergência
   em qualquer célula interrompe o script com `assert`.

## Recomendação

1. **Atacar a segunda compra nos primeiros 90 dias**: só 1,05% volta em
   até 3 meses. Pós-venda, lembrete de reposição e oferta de segunda
   compra valem mais que desconto de aquisição — a coorte nova já chega
   grande (6 mil+/mês em 2018) e some igual.
2. **Não comemorar coorte grande sem olhar a linha dela**: nov/2017
   trouxe 7.060 clientes e reteve 0,57% no mês 1. Campanha que só mede
   aquisição esconde o vazamento.
3. **Investigar categoria antes de culpar o cliente**: marketplace com
   compra única pode ser mix de produto (item que não se recompra), não
   insatisfação. O próximo passo honesto é cohort por categoria — sem
   isso, meta de retenção é chute.

## Limites honestos

- **Recompra baixíssima**: com 97% de compra única, a retenção fica
  abaixo de 1% em todo mês e pequenas diferenças entre coortes são
  ruído (dezenas de clientes). Não dá para declarar "coorte X retém
  melhor" com confiança estatística aqui.
- **Censura no fim da base**: coortes de 2018 só são observáveis por
  poucos meses; ago/2018 ainda é mês incompleto (base termina dia 29).
- **Dataset antigo (2016–2018)**: estudo de método, não decisão de
  campanha real hoje.
- **Retenção aqui é "comprou de novo no mês"**, não assinatura nem
  cliente ativo: quem volta no mês 6 sem passar pelos meses 1–5 conta
  no mês 6 e não nos anteriores. É o padrão de cohort de e-commerce,
  mas precisa ser dito.
- Só os resumos agregados vão para o repositório; nenhuma linha por
  cliente é publicada.

## Como rodar

Requer os CSVs públicos da Olist (Kaggle: *Brazilian E-Commerce Public
Dataset by Olist*) em `/tmp/olist/` — caminho definido em
`src/cohort.py` (`DATA`), ajuste se os seus estiverem em outro lugar.

```bash
pip install pandas
python3 src/cohort.py      # gera results/ e confere SQL x Pandas
python3 -m pytest tests    # 4 testes
```

## Estrutura

```
sql/01_cohort.sql                 ativos por (coorte, idade) em SQL (SQLite)
src/cohort.py                     carga, matriz, retenção, heatmap e conferência
tests/test_cohort.py              totais, censura, SQL x Pandas, sanidade
results/cohort_retencao_pct.csv   retenção % por coorte x idade
results/cohort_clientes_ativos.csv clientes ativos por coorte x idade
results/retencao_por_idade.csv    retenção agregada ponderada por idade
results/heatmap.svg               gráfico do README
```

## Parâmetros de segurança e código limpo

Regra permanente dos meus projetos (definida em 30/12/2026): revisar antes
de publicar — nenhum segredo no frontend, entradas validadas, consultas
parametrizadas, saída escapada contra XSS, permissão conferida em acesso
por id (IDOR/BOLA), servidor sem chamar endereço arbitrário (SSRF), senha
só com hash forte e salt, limite contra abuso de requisições, rotas
administrativas sem exposição/enumeração e erro genérico para o usuário.
Código limpo: nomes claros, funções pequenas com uma responsabilidade,
erro explícito, testes das regras e refatoração sem mudar comportamento.
Abaixo, o que se aplica **neste** projeto — sem afirmar proteção que ele
não tem.

- **Aplica:** nenhum segredo no repositório (não há credencial nem chave;
  os dados brutos ficam fora, em `/tmp/olist`); privacidade por desenho —
  só matrizes agregadas por coorte são publicadas, nenhuma linha por
  cliente com id vai para o Git; números conferidos em duas ferramentas
  (SQL × Pandas) com `assert` explícito se divergirem; testes
  automatizados de totais, censura e retenção; célula não observável
  marcada como vazia em vez de zero inventado.
- **Não se aplica:** não há servidor, login, senha, formulário, upload,
  pagamento nem rota administrativa — então XSS, CSRF, IDOR/BOLA, SSRF,
  rate limit e hash de senha não têm onde atuar aqui. A consulta SQL é
  fixa, sem entrada de usuário (nada para parametrizar); se um dia ela
  receber filtro externo, entra parametrizada. O SVG é gerado só de
  números calculados, sem texto vindo de fora.
- **Código limpo:** funções separadas por responsabilidade (carga,
  coorte, matriz, retenção, conferência, gráfico), regra de censura
  escrita em um lugar só e limites declarados neste README em vez de
  escondidos.

<sub>oguro</sub>
