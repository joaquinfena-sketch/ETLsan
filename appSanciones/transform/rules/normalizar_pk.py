# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 15:22:59 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd
import re

NOMBRE = "Normalización (P.K.)"

# ---------------------------
# PATRONES BASE (PK y KM)
# ---------------------------

# Variantes de PK: PK, P.K, P K, P. K. etc.
_RE_PK = re.compile(r"\bP\s*\.?\s*K\s*\.?(?=\b|\d)", flags=re.IGNORECASE)

# Variantes de KM: KM, K.M, K M, K. M. etc.
_RE_KM = re.compile(r"\bK\s*\.?\s*M\s*\.?(?=\b|\d)", flags=re.IGNORECASE)

# ---------------------------
# PATRONES NUMÉRICOS
# ---------------------------

# P.K.4 2  |  P.K 4 2  ->  P.K. 4,2
_RE_PK_NUM_ESP_NUM = re.compile(r"(P\.K\.)\s*(\d+)\s+(\d)\b")

# P.K=4,5 | P.K:4.5 | P.K = 4,5  ->  P.K. 4,5
_RE_PK_SEPARADOR = re.compile(r"(P\.K\.)\s*[:=]\s*")

# P.K.4,5 -> P.K. 4,5
_RE_PK_SIN_ESPACIO = re.compile(r"(P\.K\.)\s*(\d)")

# PK56 / KM56  -> P.K. 56
_RE_PK_NUM_JUNTO = re.compile(r"(P\.K\.)(\d+)\b")


# ---------------------------
# FUNCIÓN PRINCIPAL
# ---------------------------

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    df = df.copy()

    original = df[columna_via].astype(str)
    s = original

    # 1) Unificar PK -> P.K.
    s = s.apply(lambda x: _RE_PK.sub("P.K.", x))

    # 2) Unificar KM -> P.K.
    s = s.apply(lambda x: _RE_KM.sub("P.K.", x))

    # 3) Separadores raros
    s = s.apply(lambda x: _RE_PK_SEPARADOR.sub(r"\1 ", x))

    # 4) Espacio tras P.K.
    s = s.apply(lambda x: _RE_PK_SIN_ESPACIO.sub(r"\1 \2", x))

    # 5) Caso "4 2" -> "4,2"
    s = s.apply(lambda x: _RE_PK_NUM_ESP_NUM.sub(r"\1 \2,\3", x))
    
    # 5.2) Caso PK56 / KM56 -> P.K. 56
    s = s.apply(lambda x: _RE_PK_NUM_JUNTO.sub(r"\1 \2", x))

    # 5.5) Corregir P.K.. (doble punto) y variantes tipo P.K.... -> P.K.
    s = s.str.replace(r"P\.K\.\s*\.+", "P.K.", regex=True)

    # 6) Limpieza final
    s = s.str.replace(r"\s+", " ", regex=True).str.strip()

    df[columna_via] = s

    modificados = (original != s).sum()

    df_pasan = df
    df_descartan = df.iloc[0:0].copy()
    return df_pasan, df_descartan, None, {"modificados": int(modificados)}
