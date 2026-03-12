# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 14:11:54 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd
import re

NOMBRE = "Cribado 2 (palabra>6 y sin guion)"

_patron_palabra_larga = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ/]{6,}")

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    serie = df[columna_via].astype(str)

    # Condición: NO contiene guion
    sin_guion = ~serie.str.contains("-", regex=False, na=False)

    # Condición: contiene una “palabra” de 7+ letras seguidas (=> >6)
    # (incluye letras con acentos)
    palabra_larga = serie.apply(lambda x: bool(_patron_palabra_larga.search(x)))

    # Descarta si ambas condiciones se cumplen
    mask_descarta = sin_guion & palabra_larga

    df_descartan = df[mask_descarta].copy()
    df_pasan = df[~mask_descarta].copy()

    return df_pasan, df_descartan, "palabra_larga_sin_guion"
