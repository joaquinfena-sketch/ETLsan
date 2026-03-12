# -*- coding: utf-8 -*-
import pandas as pd
import re
from enrich.db_lookup import get_engine, load_catalogo_provincia, derive_prefixes_and_literals

NOMBRE = "Cribado (regex sin PK/KM) [BD + números fuera de match]"

def aplicar(df: pd.DataFrame, columna_via: str, provincia: str, **kwargs):
    """
    Descarta filas que:
      - contienen 1+ carreteras que hacen MATCH exacto en BD
      - pero NO tienen ningún número fuera de esas carreteras (no hay PK/KM ni nada equivalente)
    Es decir, solo hay números "de carretera" y nada más representable.
    """

    engine = get_engine()
    catalogo = load_catalogo_provincia(engine, provincia)

    # Prefijos dinámicos según catálogo (para extraer candidatos)
    prefijos, _ = derive_prefixes_and_literals(catalogo)
    pref_alt = "|".join(sorted({p.upper() for p in prefijos}, key=len, reverse=True))

    # Regex para extraer candidatos de carretera (con o sin guion, con sufijo opcional)
    # Ejemplos: "CO 3105", "CO-3105", "CO3105", "N 432A", "A 4R2"
    cand_re = re.compile(
        rf"\b(?P<pref>{pref_alt})\s*[-.\s]?\s*(?P<num>\d{{1,5}})\s*(?P<suf>R\d+|R|[A-Z])?\b",
        re.IGNORECASE
    )

    # Canonizador para comparar con BD
    def canon(pref: str, num: str, suf: str | None) -> str:
        pref = pref.upper()
        suf = (suf or "").upper()
        return f"{pref}-{num}{suf}"

    # Construimos set canónico del catálogo BD para la provincia
    # (asumimos nomenclaturas ya tipo "CO-3105", "A-4R2", etc.)
    catalogo_set = set()
    for x in catalogo:
        if x is None:
            continue
        t = str(x).strip().upper()
        t = re.sub(r"\s+", "", t)
        # Asegura guion pref-num si viniera pegado (por seguridad)
        t = re.sub(r"^([A-Z]{1,4})(\d)", r"\1-\2", t)
        catalogo_set.add(t)

    # Números (entero o decimal con coma o punto)
    num_re = re.compile(r"\d+(?:[.,]\d+)?")

    df = df.copy()
    s = df[columna_via].astype(str)

    def tiene_numero_fuera_de_matches(texto: str) -> bool:
        matches = list(cand_re.finditer(texto))
        if not matches:
            # Si no hay ni candidatos, este cribado no aplica (no descartamos aquí)
            return True

        # Identifica qué matches existen en BD (canónicos)
        spans_a_borrar = []
        hay_match_bd = False

        for m in matches:
            cod = canon(m.group("pref"), m.group("num"), m.group("suf"))
            # canonizamos también el caso sin espacios por si acaso
            cod2 = re.sub(r"\s+", "", cod)
            if cod2 in catalogo_set:
                hay_match_bd = True
                spans_a_borrar.append((m.start(), m.end()))

        if not hay_match_bd:
            # Si ninguna carretera hace match BD, este cribado no aplica aquí
            return True

        # “Borramos” (sustituimos por espacios) los spans de carreteras que hicieron match BD
        chars = list(texto)
        for a, b in spans_a_borrar:
            for i in range(a, b):
                chars[i] = " "
        resto = "".join(chars)

        # Si en el resto hay algún número => hay PK / valor representable
        return bool(num_re.search(resto))

    # DESCARTA si NO hay número fuera de los matches BD
    mask_desc = ~s.apply(tiene_numero_fuera_de_matches)

    df_pasan = df[~mask_desc].copy()
    df_desc = df[mask_desc].copy()
    return df_pasan, df_desc, "regex_sin_PK"
