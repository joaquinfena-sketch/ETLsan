# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 14:56:34 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd
import re

NOMBRE = "Cribado 3 (>=2 cadenas de >=5 caracteres)"

# “Cadenas” de caracteres válidos (letras con acentos y /), de longitud 5 o más
_PATRON_CADENAS = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ/]{5,}")


def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    serie = df[columna_via].astype(str)

    # True si hay 2 o más cadenas (tokens) de longitud >=5
    mask_descarta = serie.apply(lambda x: len(_PATRON_CADENAS.findall(x)) >= 2)

    df_descartan = df[mask_descarta].copy()
    df_pasan = df[~mask_descarta].copy()

    return df_pasan, df_descartan, "dos_cadenas_largas"
