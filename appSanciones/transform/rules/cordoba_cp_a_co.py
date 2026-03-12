# -*- coding: utf-8 -*-
"""
Created on Fri Feb  6 10:59:27 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd

NOMBRE = "Normalización (CP -> CO) [solo Córdoba]"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    """
    Sustituye el prefijo CP por CO cuando aparece como token de carretera (solo si va seguido de número).
    Cubre: "CP 3105", "CP-3105", "CP.3105", "CP. 3105", "CP3105"
    Luego normaliza a "CO-<num>".
    """
    df = df.copy()
    s0 = df[columna_via].astype(str)

    # 1) CP -> CO si CP va seguido de número (con separador opcional o pegado)
    # Cubre: "CP 3105", "CP-3105", "CP.3105", "CP3105", "CP186CON..."
    s1 = s0.str.replace(
        r"\bCP(?=\s*[-.\s]?\s*\d)",
        "CO",
        regex=True
    )
    
    # 2) Canoniza a CO-<num> aunque luego venga texto pegado (CO186CON -> CO-186CON)
    s1 = s1.str.replace(
        r"\bCO\s*[-.\s]?\s*(\d{1,5})",
        r"CO-\1",
        regex=True
    )


    df[columna_via] = s1
    modificados = int((s0 != s1).sum())

    # No descarta nada
    return df, df.iloc[0:0].copy(), None, {"modificados": modificados}
