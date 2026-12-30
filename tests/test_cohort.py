import sys
import pathlib

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "src"))
from cohort import (ULTIMO_MES, com_coorte, conferir_sql, load,
                    matriz_ativos, retencao_agregada, retencao_pct)


def _matrizes():
    df = com_coorte(load())
    ativos = matriz_ativos(df)
    return df, ativos, retencao_pct(ativos)


def test_totais_e_mes_zero():
    df, ativos, pct = _matrizes()
    # Toda coorte nasce com 100% no mês 0 e soma todos os clientes.
    assert (pct[0] == 100).all()
    assert int(ativos[0].sum()) == df.customer_unique_id.nunique() == 93357
    assert df.order_id.nunique() == 96477


def test_censura_nao_e_zero():
    _, ativos, _ = _matrizes()
    for coorte in ativos.index:
        for idade in ativos.columns:
            if coorte + idade > ULTIMO_MES:
                assert pd.isna(ativos.loc[coorte, idade])
            else:
                assert not pd.isna(ativos.loc[coorte, idade])


def test_sql_confere_com_pandas():
    df, ativos, _ = _matrizes()
    assert conferir_sql(df, ativos)


def test_retencao_baixa_e_agregada():
    _, ativos, pct = _matrizes()
    agregada = retencao_agregada(ativos, pct)
    mes1 = agregada.loc[agregada.idade_meses == 1].iloc[0]
    assert mes1.clientes_elegiveis == 87213
    assert mes1.clientes_ativos == 421
    assert abs(mes1.retencao_pct - 0.483) < 0.001
    # Nenhum mês depois do 0 passa de 1%: é o achado central.
    assert (agregada.loc[agregada.idade_meses > 0, "retencao_pct"] < 1).all()
