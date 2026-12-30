"""Cohort de retenção de clientes — Olist (SQL + Pandas).

Pergunta de negócio: depois da primeira compra, quantos clientes voltam
nos meses seguintes — e a retenção melhora ou piora nas coortes novas?

Recorte igual ao projeto RFM: pedidos entregues com pagamento,
agrupados por customer_unique_id (customer_id muda a cada pedido).
Coorte = mês da primeira compra; idade = meses desde a coorte.
Célula que ainda não pôde ser observada (coorte + idade passa do fim
da base, ago/2018) fica vazia — nunca zero, porque zero afirmaria
"ninguém voltou" sem ter dado para saber.
"""
import pathlib
import sqlite3

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = pathlib.Path("/tmp/olist")  # CSVs públicos da Olist (Kaggle)
ULTIMO_MES = pd.Period("2018-08", "M")  # base termina em 29/08/2018
IDADE_MAX_HEATMAP = 12


def load():
    orders = pd.read_csv(DATA / "olist_orders_dataset.csv",
                         parse_dates=["order_purchase_timestamp"])
    customers = pd.read_csv(DATA / "olist_customers_dataset.csv")
    payments = pd.read_csv(DATA / "olist_order_payments_dataset.csv")
    delivered = orders[orders.order_status == "delivered"].copy()
    pay = payments.groupby("order_id", as_index=False).payment_value.sum()
    return (delivered
            .merge(customers[["customer_id", "customer_unique_id"]],
                   on="customer_id")
            .merge(pay, on="order_id"))


def com_coorte(df):
    """Adiciona mes_compra, coorte (1ª compra) e idade em meses."""
    out = df.copy()
    out["mes_compra"] = out.order_purchase_timestamp.dt.to_period("M")
    out["coorte"] = out.groupby("customer_unique_id").mes_compra.transform("min")
    out["idade_meses"] = ((out.mes_compra.dt.year - out.coorte.dt.year) * 12
                          + (out.mes_compra.dt.month - out.coorte.dt.month))
    return out


def matriz_ativos(df):
    """Clientes ativos por (coorte, idade); NaN onde não é observável."""
    ativos = (df.groupby(["coorte", "idade_meses"]).customer_unique_id
              .nunique().unstack())
    ativos = ativos.reindex(columns=range(0, int(df.idade_meses.max()) + 1))
    for coorte in ativos.index:
        for idade in ativos.columns:
            if coorte + idade > ULTIMO_MES:
                ativos.loc[coorte, idade] = pd.NA
            elif pd.isna(ativos.loc[coorte, idade]):
                ativos.loc[coorte, idade] = 0
    return ativos.astype("Int64")


def retencao_pct(ativos):
    """Ativos / tamanho da coorte (idade 0), em %."""
    return ativos.div(ativos[0], axis=0) * 100


def retencao_agregada(ativos, pct):
    """Retenção média ponderada por idade, só coortes observáveis."""
    linhas = []
    for idade in ativos.columns:
        observavel = ativos[idade].notna()
        elegiveis = int(ativos.loc[observavel, 0].sum())
        ativos_idade = int(ativos.loc[observavel, idade].sum())
        linhas.append({
            "idade_meses": int(idade),
            "clientes_elegiveis": elegiveis,
            "clientes_ativos": ativos_idade,
            "retencao_pct": round(ativos_idade / elegiveis * 100, 3),
        })
    return pd.DataFrame(linhas)


def conferir_sql(df, ativos):
    """Mesma matriz em SQL (SQLite) tem de bater célula a célula."""
    con = sqlite3.connect(":memory:")
    df[["customer_unique_id", "order_purchase_timestamp"]].to_sql(
        "pedidos", con, index=False)
    sql = (ROOT / "sql" / "01_cohort.sql").read_text()
    check = pd.read_sql(sql, con)
    check["coorte"] = pd.PeriodIndex(check.coorte, freq="M")
    matriz_sql = check.pivot(index="coorte", columns="idade_meses",
                             values="clientes_ativos")
    for coorte in ativos.index:
        for idade in ativos.columns:
            esperado = ativos.loc[coorte, idade]
            obtido = matriz_sql.get(idade, pd.Series(dtype=float)).get(coorte, 0)
            if pd.isna(obtido):
                obtido = 0
            if pd.isna(esperado):
                assert coorte + idade > ULTIMO_MES, (coorte, idade)
            else:
                assert int(esperado) == int(obtido or 0), (coorte, idade)
    return True


def _cor(pct):
    """Intensidade laranja/vermelha proporcional à retenção (máx ~0,8%)."""
    intensidade = min(float(pct) / 0.8, 1.0)
    r = int(32 + intensidade * (249 - 32))
    g = int(28 + intensidade * (115 - 28))
    b = int(40 + intensidade * (22 - 40))
    return f"rgb({r},{g},{b})"


def heatmap_svg(pct, caminho):
    """Heatmap coortes 2017-01..2018-07 × idades 0..12 (SVG do README).

    Coortes de 2016 (262 e 1 cliente) ficam fora do gráfico por tamanho;
    estão no CSV. Idade 0 é 100% por definição e ganha cor própria.
    """
    coortes = [c for c in pct.index
               if pd.Period("2017-01", "M") <= c <= pd.Period("2018-07", "M")]
    idades = list(range(0, IDADE_MAX_HEATMAP + 1))
    cw, ch, x0, y0 = 52, 26, 92, 96
    largura = x0 + cw * len(idades) + 24
    altura = y0 + ch * len(coortes) + 64
    partes = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" '
        f'height="{altura}" viewBox="0 0 {largura} {altura}" '
        'font-family="system-ui,sans-serif">',
        f'<rect width="{largura}" height="{altura}" fill="#17131F"/>',
        '<text x="24" y="40" font-size="24" font-weight="800" '
        'fill="#F5F1EA">Cohort de retenção — Olist</text>',
        '<text x="24" y="66" font-size="14" fill="#B8B0C4">'
        '% da coorte que comprou de novo, por meses desde a 1ª compra '
        '(mês 0 = 100%)</text>',
    ]
    for j, idade in enumerate(idades):
        partes.append(
            f'<text x="{x0 + j * cw + cw / 2}" y="{y0 - 8}" font-size="12" '
            f'fill="#B8B0C4" text-anchor="middle">{idade}</text>')
    for i, coorte in enumerate(coortes):
        y = y0 + i * ch
        partes.append(
            f'<text x="{x0 - 10}" y="{y + ch / 2 + 4}" font-size="12" '
            f'fill="#B8B0C4" text-anchor="end">{coorte}</text>')
        for j, idade in enumerate(idades):
            valor = pct.loc[coorte, idade]
            x = x0 + j * cw
            if pd.isna(valor):
                partes.append(
                    f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" '
                    f'height="{ch - 2}" rx="4" fill="#100E14"/>')
                continue
            cor = "#DC2626" if idade == 0 else _cor(valor)
            rotulo = "100%" if idade == 0 else f"{float(valor):.2f}%".replace(".", ",")
            partes.append(
                f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" '
                f'height="{ch - 2}" rx="4" fill="{cor}"/>'
                f'<text x="{x + cw / 2}" y="{y + ch / 2 + 4}" font-size="10.5" '
                f'fill="#F5F1EA" text-anchor="middle">{rotulo}</text>')
    partes.append(
        f'<text x="24" y="{altura - 28}" font-size="12" fill="#8f86a3">'
        'Célula vazia = ainda não observável no fim da base (ago/2018), '
        'não é zero.</text>')
    partes.append(
        f'<text x="{largura - 24}" y="{altura - 10}" font-size="11" '
        'fill="#8f86a3" text-anchor="end">oguro</text></svg>')
    caminho.write_text("\n".join(partes))


if __name__ == "__main__":
    df = com_coorte(load())
    ativos = matriz_ativos(df)
    pct = retencao_pct(ativos)
    conferir_sql(df, ativos)
    agregada = retencao_agregada(ativos, pct)

    resultados = ROOT / "results"
    resultados.mkdir(exist_ok=True)
    pct_out = pct.copy()
    pct_out.index = pct_out.index.astype(str)
    pct_out.round(3).to_csv(resultados / "cohort_retencao_pct.csv",
                            index_label="coorte")
    ativos_out = ativos.copy()
    ativos_out.index = ativos_out.index.astype(str)
    ativos_out.to_csv(resultados / "cohort_clientes_ativos.csv",
                      index_label="coorte")
    agregada.to_csv(resultados / "retencao_por_idade.csv", index=False)
    heatmap_svg(pct, resultados / "heatmap.svg")

    clientes = df.customer_unique_id.nunique()
    pedidos = df.order_id.nunique()
    recompra = int((df.groupby("customer_unique_id").size() > 1).sum())
    recompra_outro_mes = int(df[df.idade_meses > 0].customer_unique_id.nunique())
    print(f"pedidos {pedidos} clientes {clientes} "
          f"recompra {recompra} ({recompra / clientes * 100:.2f}%) "
          f"recompra_outro_mes {recompra_outro_mes}")
    print(agregada.head(13).to_string(index=False))
    # "Voltou alguma vez em até k meses", só coortes com janela completa.
    primeira_recompra = (df[df.idade_meses > 0]
                         .groupby("customer_unique_id").idade_meses.min())
    coorte_cliente = df.groupby("customer_unique_id").coorte.first()
    for k in (3, 6, 12):
        elegiveis = coorte_cliente[coorte_cliente + k <= ULTIMO_MES].index
        voltaram = int(primeira_recompra.reindex(elegiveis).le(k).sum())
        print(f"voltou em ate {k} meses: {voltaram}/{len(elegiveis)} "
              f"({voltaram / len(elegiveis) * 100:.2f}%)")
    print("SQL x Pandas: OK")
