# -*- coding: utf-8 -*-
import pandas as pd
import re
from enrich.db_lookup import get_engine, load_catalogo_provincia, derive_prefixes_and_literals

NOMBRE = "Normalización (guiones en carreteras)"

def aplicar(df: pd.DataFrame, columna_via: str, provincia: str, **kwargs):
    """
    Objetivo EXACTO:
    - Detectar dentro del texto patrones tipo PREF(espacio|guion|nada)NUM
    - Reescribir SOLO esa parte como PREF-NUM
    - NO tocar nada más (ni PK, ni espacios, ni comas, ni sufijos fuera del código)
    """
    engine = get_engine()
    catalogo = load_catalogo_provincia(engine, provincia)
    prefijos, _ = derive_prefixes_and_literals(catalogo)
    pref_alt = "|".join(sorted({p.upper() for p in prefijos}, key=len, reverse=True))
    


    # Captura SOLO prefijo + separador opcional + número.
    # Importante: NO captura espacios posteriores, NO captura PK, NO captura texto extra.
    # Ejemplos que captura:
    #   "A  422" -> pref=A, num=422
    #   "A-422"  -> pref=A, num=422
    #   "A422"   -> pref=A, num=422
    #   "CO 3105" / "CO3105" / "CO-3105"
    code_re = re.compile(
        rf"\b(?P<pref>{pref_alt})\s*-?\s*(?P<num>\d{{1,5}})\b",
        re.IGNORECASE
    )

    df = df.copy()
    s0 = df[columna_via].astype(str)

    def repl(m: re.Match) -> str:
        pref = m.group("pref").upper()
        num = m.group("num")
        return f"{pref}-{num}"

    # Reemplaza SOLO el match del código (pref+num). El resto queda intacto.
    s1 = s0.str.replace(code_re, repl, regex=True)

    df[columna_via] = s1
    modificados = int((s0 != s1).sum())
    return df, df.iloc[0:0].copy(), None, {"modificados": modificados}
