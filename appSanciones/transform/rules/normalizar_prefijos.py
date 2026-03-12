# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 15:57:21 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd
import re

NOMBRE = "Normalización (prefijos con guión)"

# Prefijos que deben llevar guión si van seguidos de espacios y número
_RE_PREFIJOS = re.compile(
    r"\b(A|N|CO|CH)\s+(\d+)",
    flags=re.IGNORECASE
)

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    df = df.copy()

    original = df[columna_via].astype(str)

    # Sustituir "A 4" -> "A-4", etc.
    s = original.apply(lambda x: _RE_PREFIJOS.sub(r"\1-\2", x))

    df[columna_via] = s

    modificados = (original != s).sum()

    df_pasan = df
    df_descartan = df.iloc[0:0].copy()

    return df_pasan, df_descartan, None, {"modificados": int(modificados)}
