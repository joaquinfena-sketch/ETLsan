# -*- coding: utf-8 -*-
"""
Created on Fri Feb  6 13:13:16 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd
import re

NOMBRE = "Normalización (espacio tras número)"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    """
    Inserta un espacio cuando un número (entero o decimal)
    va seguido inmediatamente de una letra.
    Ejemplos:
      - '186CON' -> '186 CON'
      - '4.2PK'  -> '4.2 PK'
    """
    df = df.copy()
    s0 = df[columna_via].astype(str)

    # Número (entero o decimal) seguido de letra
    s1 = s0.str.replace(
        r"(\d+(?:[.,]\d+)?)([A-Za-z])",
        r"\1 \2",
        regex=True
    )

    df[columna_via] = s1
    modificados = int((s0 != s1).sum())

    # No descarta nada
    return df, df.iloc[0:0].copy(), None, {"modificados": modificados}
