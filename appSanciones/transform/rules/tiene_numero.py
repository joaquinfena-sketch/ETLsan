# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 14:11:32 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd

NOMBRE = "Cribado 1 (tiene número)"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    serie = df[columna_via].astype(str)
    mask = serie.str.contains(r"\d", regex=True, na=False)

    df_pasan = df[mask].copy()
    df_descartan = df[~mask].copy()

    return df_pasan, df_descartan, "no_tiene_numero"
