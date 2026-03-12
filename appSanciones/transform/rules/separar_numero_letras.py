# -*- coding: utf-8 -*-
"""
Created on Fri Feb  6 12:31:23 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
import pandas as pd

NOMBRE = "Normalización (separar número+letras en códigos)"

def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    """
    Inserta un espacio entre número y letras SOLO cuando parece un código de carretera.
    Ejemplos:
      - "CO-186CON CALLE ..." -> "CO-186 CON CALLE ..."
      - "CO-3402CM ..." -> "CO-3402 CM ..."
      - "A-4R2" se deja como está (R2 es sufijo típico) -> no lo tocamos
    """
    df = df.copy()
    s0 = df[columna_via].astype(str)

    # Separa número + letras SI las letras son >=2 (CON, CM, AJ...)
    # y el token empieza por prefijo típico seguido de número.
    # No toca sufijos tipo 'A' o 'R' o 'R2' (1 letra o R\d+).
    s1 = s0.str.replace(
        r"\b((?:CO|A|N|CH)\s*-\s*\d{1,5})([A-Z]{2,})\b",
        r"\1 \2",
        regex=True
    )

    # Variante sin guion: "CO3105CON" -> "CO-3105 CON" (por si llega algo así)
    s1 = s1.str.replace(
        r"\b((?:CO|A|N|CH)\s*\d{1,5})([A-Z]{2,})\b",
        lambda m: m.group(1).replace(" ", "").replace("CO", "CO-").replace("A", "A-").replace("N", "N-").replace("CH", "CH-") + " " + m.group(2),
        regex=True
    )

    df[columna_via] = s1
    modificados = int((s0 != s1).sum())
    return df, df.iloc[0:0].copy(), None, {"modificados": modificados}
