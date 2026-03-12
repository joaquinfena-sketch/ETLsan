# -*- coding: utf-8 -*-
"""
Created on Mon Feb  9 11:15:28 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd

NOMBRE = "Normalización (quitar comas no numéricas)"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    """
    Normalización de puntuación:
    1) Elimina comas que NO estén entre dos dígitos.
    2) Convierte puntos entre dígitos a coma (3.8 -> 3,8).
    3) Elimina puntos finales (ninguna cadena debe terminar en '.').
    """
    df = df.copy()
    s0 = df[columna_via].astype(str)
    s1 = s0

    # (2) Punto entre dígitos -> coma (decimales)
    s1 = s1.str.replace(r"(?<=\d)\.(?=\d)", ",", regex=True)

    # (1) Quitar comas NO numéricas (no entre dígitos)
    s1 = s1.str.replace(r"(?<!\d),(?!\d)", "", regex=True)   # coma con ningún dígito alrededor
    s1 = s1.str.replace(r"(?<!\d),(?=\d)", "", regex=True)   # coma con dígito solo a la derecha
    s1 = s1.str.replace(r"(?<=\d),(?!\d)", "", regex=True)   # coma con dígito solo a la izquierda

    # (3) Quitar puntos finales (uno o varios) + espacios al final
    s1 = s1.str.replace(r"\.*\s*$", "", regex=True)

    df[columna_via] = s1
    modificados = int((s0 != s1).sum())
    return df, df.iloc[0:0].copy(), None, {"modificados": modificados}
