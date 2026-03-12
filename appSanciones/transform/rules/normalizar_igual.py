# -*- coding: utf-8 -*-
"""
Created on Thu Feb  5 10:47:35 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd

NOMBRE = "Normalización (= -> espacio)"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    df = df.copy()
    original = df[columna_via].astype(str)

    s = original.str.replace("=", " ", regex=False)
    df[columna_via] = s

    modificados = (original != s).sum()

    df_pasan = df
    df_descartan = df.iloc[0:0].copy()
    return df_pasan, df_descartan, None, {"modificados": int(modificados)}
