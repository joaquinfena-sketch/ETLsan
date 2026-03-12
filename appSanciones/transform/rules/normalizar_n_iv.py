# -*- coding: utf-8 -*-
"""
Created on Fri Feb  6 11:52:48 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd

NOMBRE = "Normalización (N-IV -> N-4)"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    """
    Convierte variantes antiguas de la N-IV a N-4.
    Cubre ejemplos:
      - "N-IV A P.K. 377" -> "N-4 A P.K. 377"
      - "N IV P.K. 424" -> "N-4 P.K. 424"
      - "NIV P.K. 359" -> "N-4 P.K. 359"
      - "N-IVA ..." -> "N-4 ..."
    """
    df = df.copy()
    s0 = df[columna_via].astype(str)

    # Normalizamos patrones alrededor de N y IV / IVA
    s1 = s0

    # 1) N-IV, N IV, N.IV, NIV  (con opcional 'A' pegada: IVA)
    # Convertimos a N-4
    s1 = s1.str.replace(
        r"\bN\s*[-.\s]?\s*IV\b",
        "N-4",
        regex=True
    )
    s1 = s1.str.replace(
        r"\bN\s*[-.\s]?\s*IVA\b",
        "N-4",
        regex=True
    )
    s1 = s1.str.replace(
        r"\bNIV\b",
        "N-4",
        regex=True
    )
    s1 = s1.str.replace(
        r"\bNIVA\b",
        "N-4",
        regex=True
    )

    df[columna_via] = s1
    modificados = int((s0 != s1).sum())
    return df, df.iloc[0:0].copy(), None, {"modificados": modificados}
