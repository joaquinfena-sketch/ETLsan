# -*- coding: utf-8 -*-
"""
Created on Wed Feb  4 13:09:30 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


# ----------------------------
# Config de conexión (por ENV)
# ----------------------------
def get_engine() -> Engine:
    """
    Lee credenciales desde variables de entorno (recomendado).
    Ejemplo:
      export PKS_DB_USER="..."
      export PKS_DB_PASS="..."
      export PKS_DB_HOST="192.168.0.11"
      export PKS_DB_PORT="3306"
      export PKS_DB_NAME="pks"
    """
    user = os.environ.get("PKS_DB_USER", "")
    password = os.environ.get("PKS_DB_PASS", "")
    host = os.environ.get("PKS_DB_HOST", "192.168.0.11")
    port = os.environ.get("PKS_DB_PORT", "3306")
    dbname = os.environ.get("PKS_DB_NAME", "pks")

    if not user or not password:
        raise RuntimeError(
            "Faltan credenciales. Define PKS_DB_USER y PKS_DB_PASS en variables de entorno."
        )

    url = f"mysql+pymysql://{user}:{password}@{host}:{port}/{dbname}"
    return create_engine(url, pool_pre_ping=True)


# ----------------------------
# Carga catálogo por provincia
# ----------------------------
_SQL_CATALOGO = """
SELECT DISTINCT c.id_carretera, c.nomenclatura
FROM pk p
JOIN carretera c ON c.id_carretera = p.id_carretera
WHERE p.provincia = :provincia
"""

_catalog_cache: Dict[str, Dict[str, int]] = {}      # provincia -> {NOMENCLATURA_UPPER: id}
_prefix_cache: Dict[str, Set[str]] = {}             # provincia -> {A, CO, N, ...}
_literal_cache: Dict[str, Set[str]] = {}            # provincia -> tokens literales (sin guion)
_regex_cache: Dict[str, re.Pattern] = {}            # provincia -> regex compilado


def load_catalogo_provincia(engine: Engine, provincia: str) -> Dict[str, int]:
    if provincia in _catalog_cache:
        return _catalog_cache[provincia]

    df = pd.read_sql(text(_SQL_CATALOGO), engine, params={"provincia": provincia})
    # Normalizamos a UPPER para comparaciones rápidas
    catalogo = {str(row["nomenclatura"]).strip().upper(): int(row["id_carretera"])
                for _, row in df.iterrows()}

    _catalog_cache[provincia] = catalogo
    return catalogo


def derive_prefixes_and_literals(catalogo: Dict[str, int]) -> Tuple[Set[str], Set[str]]:
    """
    A partir de nomenclaturas tipo 'CO-3105', 'A-4', etc, saca:
      - prefijos: CO, A, N, CH, ...
      - literales: tokens raros sin '-' (p.ej. 'CTPN' si existiera)
    """
    prefixes: Set[str] = set()
    literals: Set[str] = set()

    for nom in catalogo.keys():
        if "-" in nom:
            pref = nom.split("-", 1)[0].strip()
            if pref.isalpha():
                prefixes.add(pref)
        else:
            # Si no tiene '-', puede ser literal tipo 'CTPN'
            token = nom.strip()
            # lo dejamos solo si es "palabra" compacta (sin espacios)
            if token and " " not in token:
                literals.add(token)

    return prefixes, literals


def get_regex_for_provincia(provincia: str, catalogo: Dict[str, int]) -> re.Pattern:
    """
    Regex dinámico basado en prefijos reales de la provincia.
    Captura variantes:
      - A  4 / A-4 / A4
      - CO 3105 / CO-3105 / CO3105
      - sufijos: A/a, R, R1, R2...
      - también encuentra múltiples en una misma celda (cruces con /, CON, etc.)
    """
    if provincia in _regex_cache:
        return _regex_cache[provincia]

    prefixes, literals = derive_prefixes_and_literals(catalogo)
    _prefix_cache[provincia] = prefixes
    _literal_cache[provincia] = literals

    # Ordenar por longitud descendente evita que "C" capture antes que "CO" si existiera
    prefixes_sorted = sorted(prefixes, key=len, reverse=True)
    if not prefixes_sorted and not literals:
        # provincia sin datos
        pattern = r"$^"  # no match
        _regex_cache[provincia] = re.compile(pattern)
        return _regex_cache[provincia]

    pref_alt = "|".join(map(re.escape, prefixes_sorted)) if prefixes_sorted else r"(?!x)x"
    # Grupo principal: prefijo + número + sufijo opcional
    # - separador opcional: espacios y/o guion
    # - número: 1-5 dígitos (ajusta si lo necesitas)
    # - sufijo: R, R1, R2..., o una letra (A)
    code_pat = rf"\b(?:{pref_alt})\s*-?\s*(?:\d{{1,5}})\s*(?:(?:R\d+|R|[A-Z])?)\b"


    # Literales raros (si existen) como palabras completas
    lit_pat = ""
    if literals:
        lit_alt = "|".join(map(re.escape, sorted(literals, key=len, reverse=True)))
        lit_pat = rf"|\b(?P<lit>{lit_alt})\b"

    # Caso romano para N IV -> N-4 (solo si 'N' existe como prefijo en provincia)
    roman_pat = ""
    if "N" in prefixes:
        roman_pat = r"|\bN\s*-?\s*(?P<roman>[IVXLCDM]+)\b"

    full = f"(?:{code_pat}{lit_pat}{roman_pat})"
    _regex_cache[provincia] = re.compile(full, flags=re.IGNORECASE)
    return _regex_cache[provincia]


# ----------------------------
# Canonización / matching
# ----------------------------
_ROMAN_MAP = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman_to_int(s: str) -> Optional[int]:
    s = s.upper().strip()
    if not s or any(ch not in _ROMAN_MAP for ch in s):
        return None
    total = 0
    prev = 0
    for ch in reversed(s):
        val = _ROMAN_MAP[ch]
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    return total


def normalize_text_for_matching(text_value: str) -> str:
    """
    Normalización ligera para ayudar al extractor:
    - UPPER
    - guiones raros -> '-'
    - puntos típicos -> espacio (para P.K. / KM.)
    """
    t = str(text_value)
    t = t.replace("–", "-").replace("—", "-")
    t = t.upper()
    # unificamos puntos y comas que separan tokens
    t = re.sub(r"[.,:;]", " ", t)
    # colapsar espacios (por si se llama aquí desde fuera)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def canonicalize_code(prefix: str, num: str, suf: str) -> str:
    """
    - prefix: letras (A, CO, N, ...)
    - num: dígitos
    - suf: R, R2, A...
    """
    p = prefix.upper().replace("0", "O")  # por si viene C0-... => CO-...
    n = str(int(num))  # quita ceros a la izquierda
    s = (suf or "").upper().strip()
    return f"{p}-{n}{s}"


@dataclass
class MatchResult:
    candidatos: List[str]
    match: Optional[str]
    id_carretera: Optional[int]
    db_match: bool


def extract_and_match(text_value: str, provincia: str, catalogo: Dict[str, int]) -> MatchResult:
    regex = get_regex_for_provincia(provincia, catalogo)

    t = normalize_text_for_matching(text_value)
    candidatos: List[str] = []

    for m in regex.finditer(t):
        gd = m.groupdict()

        # 1) Literal
        if gd.get("lit"):
            cand = gd["lit"].strip().upper()
            if cand:
                candidatos.append(cand)
            continue

        # 2) Romano (N IV)
        if gd.get("roman"):
            val = roman_to_int(gd["roman"])
            if val is not None:
                candidatos.append(f"N-{val}")
            continue

        # 3) Código normal (prefijo + num + suf)
        pref = gd.get("prefix")
        num = gd.get("num")
        suf = gd.get("suf") or ""
        if pref and num:
            candidatos.append(canonicalize_code(pref, num, suf))

    # Dedup preservando orden
    seen = set()
    candidatos_unique = []
    for c in candidatos:
        if c not in seen:
            seen.add(c)
            candidatos_unique.append(c)

    # Match exacto contra catálogo (en UPPER)
    match = None
    idc = None
    for c in candidatos_unique:
        if c in catalogo:
            match = c
            idc = catalogo[c]
            break

    return MatchResult(
        candidatos=candidatos_unique,
        match=match,
        id_carretera=idc,
        db_match=(match is not None),
    )


def enrich_with_db_match(df: pd.DataFrame, provincia: str, columna_via: str, engine: Engine) -> pd.DataFrame:
    """
    Añade columnas:
      - candidatos_carretera
      - carretera_match
      - id_carretera_match
      - db_match (bool)
    """
    catalogo = load_catalogo_provincia(engine, provincia)

    # Aplicación fila a fila (simple y robusto).
    # Si luego necesitas más rendimiento, lo vectorizamos.
    results = df[columna_via].astype(str).apply(lambda x: extract_and_match(x, provincia, catalogo))

    out = df.copy()
    out["candidatos_carretera"] = results.apply(lambda r: "|".join(r.candidatos))
    out["carretera_match"] = results.apply(lambda r: r.match)
    out["id_carretera_match"] = results.apply(lambda r: r.id_carretera)
    out["db_match"] = results.apply(lambda r: r.db_match)
    out["road_like"] = out["candidatos_carretera"].astype(str).str.len().gt(0)

    return out

def filtrar_por_patron_carretera(df: pd.DataFrame, provincia: str, columna_via: str, engine: Engine):
    """
    Cribado tipo A:
    - Consulta BD para sacar prefijos reales (vía el catálogo)
    - Construye regex dinámico
    - Pasa si el texto contiene patrón (prefijo + número), NO añade columnas
    """
    catalogo = load_catalogo_provincia(engine, provincia)
    regex = get_regex_for_provincia(provincia, catalogo)
    print(f"[DEBUG] Regex '{provincia}': {regex}")


    s = df[columna_via].astype(str).apply(normalize_text_for_matching)
    mask = s.str.contains(regex, na=False)

    df_pasan = df[mask].copy()
    df_desc = df[~mask].copy()
    return df_pasan, df_desc, "sin_regex"

import pandas as pd
from sqlalchemy.engine import Engine

def filtrar_por_match_exacto_bd(df: pd.DataFrame, provincia: str, columna_via: str, engine: Engine):
    """
    Cribado estricto:
    - Usa el catálogo de carreteras de la provincia (BD)
    - Extrae un código candidato del texto (prefijo + número + sufijo corto)
    - Canoniza a formato tipo 'CO-3105', 'A-4', 'N-432A', 'CO-3402R', etc.
    - Si el código está en el catálogo -> pasa
    - Si no -> descarta (motivo: no_match)
    NO añade columnas.
    """
    catalogo = load_catalogo_provincia(engine, provincia)
    valid = set(normalize_text_for_matching(x) for x in catalogo)  # catálogo canonizado

    s = df[columna_via].astype(str).apply(normalize_text_for_matching)

    # Extrae primer "código carretera" dentro del texto.
    # Prefijos de la provincia (derivados del catálogo) para que sea dinámico.
    prefixes, literals = derive_prefixes_and_literals(catalogo)
    pref_alt = "|".join(sorted({p.upper() for p in prefixes}, key=len, reverse=True))

    # Patrón: PREF -? NUM (1-5) sufijo opcional (A-Z o R\d+ o R)
    code_re = rf"\b(?:{pref_alt})\s*-\s*(\d{{1,5}})(?:\s*(R\d+|R|[A-Z]))?\b|\b(?:{pref_alt})\s*(\d{{1,5}})(?:\s*(R\d+|R|[A-Z]))?\b"

    # Función para construir el código canonizado desde el match
    import re
    def _extract_code(txt: str):
        m = re.search(code_re, txt)
        if not m:
            return None
        # m.group(0) es el texto completo coincidente
        raw = m.group(0)
        # Canonización simple: quitar espacios, unificar separador a '-'
        raw = re.sub(r"\s+", "", raw)
        raw = raw.replace(".", "").replace(",", "")
        # Asegurar guion entre prefijo y número
        raw = re.sub(r"^([A-Z]{1,4})(\d)", r"\1-\2", raw)     # CO3105 -> CO-3105
        raw = re.sub(r"^([A-Z]{1,4})-(\d+)([A-Z])$", r"\1-\2\3", raw)  # CO-432 A -> CO-432A (por si quedara)
        return raw

    codigos = s.apply(_extract_code)
    mask = codigos.notna() & codigos.isin(valid)

    df_pasan = df[mask].copy()
    df_desc = df[~mask].copy()
    return df_pasan, df_desc, "no_match"



_PK_RE = re.compile(
    r"\b(?:P\.?\s*K\.?|PK|K\.?\s*M\.?|KM|PKM)\b\D*?(\d+(?:[.,]\d+)?)",
    re.IGNORECASE
)

def _parse_pk_number(s: str):
    m = _PK_RE.search(s)
    if not m:
        return None
    val = m.group(1).replace(",", ".")
    try:
        return round(float(val), 3)
    except ValueError:
        return None

def _extract_matricula_exact(texto: str, catalogo_set: set[str]):
    """
    Busca una nomenclatura EXACTA de la BD dentro del texto.
    Devuelve la matrícula si encuentra exactamente 1 match.
    Si encuentra 0 o >1 (cruces) => None.
    """
    t = str(texto).upper()
    # match por "token" para evitar falsos positivos tipo CO-31 dentro de CO-3105
    # probamos de más larga a más corta
    hits = []
    for nom in sorted(catalogo_set, key=len, reverse=True):
        # patrón palabra completa con límites
        if re.search(rf"(?<![A-Z0-9]){re.escape(nom)}(?![A-Z0-9])", t):
            hits.append(nom)
            if len(hits) > 1:
                return None
    return hits[0] if hits else None

def localizar_y_enriquecer(df: pd.DataFrame, columna_via: str, provincia: str, engine):
    """
    Devuelve:
      - df_localizados: añade columnas matricula, P.K., latitud, longitud (+ diagnósticos)
      - df_restantes: los que NO se pudieron localizar (se quedan en filtrados)

    Extra:
      - Si no existe PK exacto en la provincia pero hay uno cercano y |delta| <= 1,
        se autocorrige el PK al de BD y se localiza (entra en localizados).
      - Si la matrícula existe en BD pero es de otra provincia, se rellena 'matricula' y 'provincia_matricula'
        y queda como no localizado.
    """
    df = df.copy()
    originales_cols = list(df.columns)  # para reordenar al final
    s = df[columna_via].astype(str)

    # ------------------------
    # Inicializar columnas nuevas (sin pisar si ya existen)
    # ------------------------
    for col, default in [
        ("motivo_no_localizado", ""),
        ("provincia_pk_encontrada", ""),
        ("provincia_matricula", ""),
        ("pk_cercano", None),
        ("delta_pk", None),
        ("pk_autocorregido", False),
    ]:
        if col not in df.columns:
            df[col] = default

    # ------------------------
    # 1) Catálogo PROVINCIAL para detectar matrículas "esperadas" en esa provincia
    # ------------------------
    q_cat = text("""
        SELECT DISTINCT c.nomenclatura
        FROM pk p
        JOIN carretera c ON c.id_carretera = p.id_carretera
        WHERE p.provincia = :prov
    """)
    catalogo = pd.read_sql(q_cat, engine, params={"prov": provincia})["nomenclatura"].astype(str).str.upper()
    catalogo_set = set(catalogo.tolist())

    # ------------------------
    # 2) Extraer matricula y PK
    # ------------------------
    df["matricula"] = s.apply(lambda x: _extract_matricula_exact(x, catalogo_set))
    df["P.K."] = s.apply(_parse_pk_number)

    # ------------------------
    # 3) Resolver id_carretera para matrículas detectadas (solo las no nulas)
    # ------------------------
    mat_ok = df["matricula"].dropna().unique().tolist()
    if mat_ok:
        q_ids = text("""
            SELECT id_carretera, UPPER(nomenclatura) AS nomenclatura
            FROM carretera
            WHERE UPPER(nomenclatura) IN :mats
        """)
        idmap = pd.read_sql(q_ids, engine, params={"mats": tuple([m.upper() for m in mat_ok])})
        map_m2id = dict(zip(idmap["nomenclatura"], idmap["id_carretera"]))
    else:
        map_m2id = {}

    df["id_carretera"] = df["matricula"].astype(str).str.upper().map(map_m2id)
    df.loc[df["matricula"].isna(), "id_carretera"] = None  # limpieza

    # ------------------------
    # 3.5) Fallback: si no se detectó por catálogo provincial, intentar detectar una matrícula real global
    #      y anotar provincia(s) donde existe en pk
    # ------------------------
    mask_sin_mat = df["matricula"].isna()
    if mask_sin_mat.any():
        cand_re_global = re.compile(r"\b([A-Z]{1,4})\s*[-.\s]?\s*(\d{1,5})(R\d+|R|[A-Z])?\b", re.IGNORECASE)

        q_all = text("SELECT UPPER(nomenclatura) AS nom FROM carretera")
        all_mats = pd.read_sql(q_all, engine)["nom"].astype(str).str.upper().tolist()
        all_set = set(all_mats)

        def detectar_global(texto: str):
            t = str(texto).upper()
            hits = []
            for m in cand_re_global.finditer(t):
                pref = m.group(1).upper()
                num = m.group(2)
                suf = (m.group(3) or "").upper()
                cod = f"{pref}-{num}{suf}"
                cod = re.sub(r"\s+", "", cod)
                cod = re.sub(r"^([A-Z]{1,4})(\d)", r"\1-\2", cod)
                if cod in all_set:
                    hits.append(cod)
                    if len(hits) > 1:
                        return None  # ambigua
            return hits[0] if hits else None

        df.loc[mask_sin_mat, "matricula"] = df.loc[mask_sin_mat, columna_via].astype(str).apply(detectar_global)

        mats_detectadas = df.loc[mask_sin_mat & df["matricula"].notna(), "matricula"].astype(str).str.upper().unique().tolist()
        if mats_detectadas:
            q_prov = text("""
                SELECT UPPER(c.nomenclatura) AS nom,
                       GROUP_CONCAT(DISTINCT p.provincia ORDER BY p.provincia SEPARATOR ', ') AS provs
                FROM carretera c
                JOIN pk p ON p.id_carretera = c.id_carretera
                WHERE UPPER(c.nomenclatura) IN :mats
                GROUP BY UPPER(c.nomenclatura)
            """)
            provs_df = pd.read_sql(q_prov, engine, params={"mats": tuple(mats_detectadas)})
            prov_map = dict(zip(provs_df["nom"], provs_df["provs"]))

            mask_fill = df["matricula"].notna() & df["provincia_matricula"].eq("")
            df.loc[mask_fill, "provincia_matricula"] = (
                df.loc[mask_fill, "matricula"].astype(str).str.upper().map(prov_map).fillna("")
            )

    # Motivos base (NO resetear después)
    df.loc[df["matricula"].isna(), "motivo_no_localizado"] = "sin_matricula"
    df.loc[df["P.K."].isna() & df["motivo_no_localizado"].eq(""), "motivo_no_localizado"] = "sin_pk"

    # Si detectamos matrícula global pero no pertenece a la provincia actual
    mask_mat_global = df["matricula"].notna() & df["motivo_no_localizado"].eq("")
    mask_otra_prov_mat = (
        mask_mat_global
        & df["provincia_matricula"].ne("")
        & (~df["provincia_matricula"].str.contains(provincia, na=False))
    )
    df.loc[mask_otra_prov_mat, "motivo_no_localizado"] = "matricula_de_otra_provincia"

    # Recalcular id_carretera también para matrículas detectadas globalmente
    mat_ok2 = df.loc[df["matricula"].notna(), "matricula"].astype(str).str.upper().unique().tolist()
    if mat_ok2:
        q_ids2 = text("""
            SELECT id_carretera, UPPER(nomenclatura) AS nomenclatura
            FROM carretera
            WHERE UPPER(nomenclatura) IN :mats
        """)
        idmap2 = pd.read_sql(q_ids2, engine, params={"mats": tuple(mat_ok2)})
        map_m2id2 = dict(zip(idmap2["nomenclatura"], idmap2["id_carretera"]))
        df["id_carretera"] = df["matricula"].astype(str).str.upper().map(map_m2id2)

    df.loc[df["matricula"].notna() & df["id_carretera"].isna() & df["motivo_no_localizado"].eq(""),
           "motivo_no_localizado"] = "matricula_no_en_bd"

    # ------------------------
    # 4) Lookup lat/long EXACTO en la provincia para (id_carretera, pk)
    # ------------------------
    candidates = df.dropna(subset=["id_carretera", "P.K."])[["id_carretera", "P.K."]].drop_duplicates()
    if len(candidates) == 0:
        df["latitud"] = None
        df["longitud"] = None
        df_localizados = df.iloc[0:0].copy()
        df_restantes = df.drop(columns=["id_carretera"], errors="ignore")
        # reorden final
        df_localizados, df_restantes = _reorden_localizacion(df_localizados, df_restantes, originales_cols)
        return df_localizados, df_restantes

    latlon_rows = []
    batch_size = 300
    pairs = list(candidates.itertuples(index=False, name=None))

    for i in range(0, len(pairs), batch_size):
        chunk = pairs[i:i+batch_size]
        conds = []
        params = {"prov": provincia}
        for j, (cid, pkval) in enumerate(chunk):
            conds.append(f"(p.id_carretera = :id{j} AND p.pk = :pk{j})")
            params[f"id{j}"] = int(cid)
            params[f"pk{j}"] = float(pkval)
        sql = f"""
            SELECT p.id_carretera, p.pk, p.latitud, p.longitud
            FROM pk p
            WHERE p.provincia = :prov AND ({' OR '.join(conds)})
        """
        latlon_rows.append(pd.read_sql(text(sql), engine, params=params))

    latlon = pd.concat(latlon_rows, ignore_index=True).drop_duplicates(subset=["id_carretera", "pk"])
    df = df.merge(
        latlon.rename(columns={"pk": "P.K."}),
        on=["id_carretera", "P.K."],
        how="left"
    )

    # ------------------------
    # 5) Diagnóstico: tiene id+pk pero sin geo en provincia
    # ------------------------
    mask_candidato = df["id_carretera"].notna() & df["P.K."].notna()
    mask_no_geo = mask_candidato & (df["latitud"].isna() | df["longitud"].isna())

    if mask_no_geo.any():
        pares_ng = df.loc[mask_no_geo, ["id_carretera", "P.K."]].drop_duplicates()

        # 5.1) ver si ese pk existe en OTRA provincia
        prov_rows = []
        pairs_list = list(pares_ng.itertuples(index=False, name=None))
        for i in range(0, len(pairs_list), 300):
            chunk = pairs_list[i:i+300]
            conds = []
            params = {}
            for j, (cid, pkval) in enumerate(chunk):
                conds.append(f"(p.id_carretera = :id{j} AND p.pk = :pk{j})")
                params[f"id{j}"] = int(cid)
                params[f"pk{j}"] = float(pkval)
            sql = f"""
                SELECT p.id_carretera, p.pk, p.provincia
                FROM pk p
                WHERE {" OR ".join(conds)}
            """
            prov_rows.append(pd.read_sql(text(sql), engine, params=params))

        prov_df = pd.concat(prov_rows, ignore_index=True) if prov_rows else pd.DataFrame(columns=["id_carretera","pk","provincia"])
        prov_df.rename(columns={"pk": "P.K."}, inplace=True)

        prov_map = (
            prov_df.sort_values("provincia")
                   .drop_duplicates(subset=["id_carretera", "P.K."])
                   .set_index(["id_carretera", "P.K."])["provincia"]
                   .to_dict()
        )

        df.loc[mask_no_geo, "provincia_pk_encontrada"] = df.loc[mask_no_geo].apply(
            lambda r: prov_map.get((r["id_carretera"], r["P.K."]), ""),
            axis=1
        )

        mask_otra = mask_no_geo & df["provincia_pk_encontrada"].ne("") & df["provincia_pk_encontrada"].ne(provincia)
        df.loc[mask_otra & df["motivo_no_localizado"].eq(""), "motivo_no_localizado"] = "pk_en_otra_provincia"

        # 5.2) si no está en otra provincia, buscar cercano ±3 en ESTA provincia
        mask_sin_en_otra = mask_no_geo & (~mask_otra)
        if mask_sin_en_otra.any():
            pares = df.loc[mask_sin_en_otra, ["id_carretera", "P.K."]].drop_duplicates()
            near_rows = []
            pairs_list = list(pares.itertuples(index=False, name=None))

            for i in range(0, len(pairs_list), 200):
                chunk = pairs_list[i:i+200]
                conds = []
                params = {"prov": provincia}
                for j, (cid, pkval) in enumerate(chunk):
                    pkf = float(pkval)
                    conds.append(f"(p.id_carretera = :idn{j} AND p.pk BETWEEN :lo{j} AND :hi{j})")
                    params[f"idn{j}"] = int(cid)
                    params[f"lo{j}"] = pkf - 3.0
                    params[f"hi{j}"] = pkf + 3.0

                sql = f"""
                    SELECT p.id_carretera, p.pk
                    FROM pk p
                    WHERE p.provincia = :prov AND ({' OR '.join(conds)})
                """
                near_rows.append(pd.read_sql(text(sql), engine, params=params))

            near_df = pd.concat(near_rows, ignore_index=True) if near_rows else pd.DataFrame(columns=["id_carretera", "pk"])

            def closest_for(cid, pk_obj):
                sub = near_df[near_df["id_carretera"] == cid]["pk"]
                if sub.empty:
                    return None, None
                sub = sub.astype(float)
                pk_obj = float(pk_obj)
                idx = (sub - pk_obj).abs().idxmin()
                pkc = float(sub.loc[idx])
                return pkc, round(pkc - pk_obj, 3)

            for idx, row in df.loc[mask_sin_en_otra, ["id_carretera", "P.K."]].iterrows():
                pkc, delta = closest_for(int(row["id_carretera"]), float(row["P.K."]))
                if pkc is not None:
                    df.at[idx, "pk_cercano"] = pkc
                    df.at[idx, "delta_pk"] = delta

                    # ✅ AUTOAJUSTE: |delta| <= 1 (incluye negativos)
                    if abs(float(delta)) <= 1.0:
                        df.at[idx, "P.K."] = float(pkc)
                        df.at[idx, "pk_autocorregido"] = True
                        # dejamos motivo vacío para que, si encuentra geo, pase a localizados
                        if df.at[idx, "motivo_no_localizado"] in ("", "pk_no_existe_en_bd", "pk_no_existe_sin_cercano", "pk_no_existe_pero_hay_cercano"):
                            df.at[idx, "motivo_no_localizado"] = ""
                    else:
                        if df.at[idx, "motivo_no_localizado"] == "":
                            df.at[idx, "motivo_no_localizado"] = "pk_no_existe_pero_hay_cercano"
                else:
                    if df.at[idx, "motivo_no_localizado"] == "":
                        df.at[idx, "motivo_no_localizado"] = "pk_no_existe_sin_cercano"

            # Si no se marcó como otra provincia y no hay cercano, marcamos no existe en BD (si sigue vacío)
            df.loc[mask_sin_en_otra & df["motivo_no_localizado"].eq(""), "motivo_no_localizado"] = "pk_no_existe_en_bd"

    # ------------------------
    # 6) Reintento de lat/long para autocorregidos (ya con PK ajustado)
    # ------------------------
    mask_retry = df["pk_autocorregido"].eq(True) & df["id_carretera"].notna() & df["P.K."].notna()
    if mask_retry.any():
        retry_pairs = df.loc[mask_retry, ["id_carretera", "P.K."]].drop_duplicates()
        latlon_rows = []
        pairs = list(retry_pairs.itertuples(index=False, name=None))

        for i in range(0, len(pairs), 300):
            chunk = pairs[i:i+300]
            conds = []
            params = {"prov": provincia}
            for j, (cid, pkval) in enumerate(chunk):
                conds.append(f"(p.id_carretera = :id{j} AND p.pk = :pk{j})")
                params[f"id{j}"] = int(cid)
                params[f"pk{j}"] = float(pkval)
            sql = f"""
                SELECT p.id_carretera, p.pk, p.latitud, p.longitud
                FROM pk p
                WHERE p.provincia = :prov AND ({' OR '.join(conds)})
            """
            latlon_rows.append(pd.read_sql(text(sql), engine, params=params))

        latlon2 = pd.concat(latlon_rows, ignore_index=True).drop_duplicates(subset=["id_carretera", "pk"])
        latlon2.rename(columns={"pk": "P.K."}, inplace=True)

        df = df.merge(latlon2, on=["id_carretera", "P.K."], how="left", suffixes=("", "_new"))
        if "latitud_new" in df.columns:
            df["latitud"] = df["latitud"].fillna(df["latitud_new"])
            df["longitud"] = df["longitud"].fillna(df["longitud_new"])
            df.drop(columns=["latitud_new", "longitud_new"], inplace=True)

    # ------------------------
    # 7) Separar localizados vs restantes
    # ------------------------
    mask_local = df["matricula"].notna() & df["P.K."].notna() & df["latitud"].notna() & df["longitud"].notna()

    df_localizados = df.loc[mask_local].copy()
    df_restantes = df.loc[~mask_local].copy()

    df_localizados.drop(columns=["id_carretera"], inplace=True, errors="ignore")
    df_restantes.drop(columns=["id_carretera"], inplace=True, errors="ignore")

    # Reorden: originales primero, luego matricula + P.K., luego el resto de nuevas al final
    df_localizados, df_restantes = _reorden_localizacion(df_localizados, df_restantes, originales_cols)
    return df_localizados, df_restantes


def _reorden_localizacion(df_localizados: pd.DataFrame, df_restantes: pd.DataFrame, originales_cols: list[str]):
    def _reordenar(dfx: pd.DataFrame) -> pd.DataFrame:
        nuevas = [c for c in dfx.columns if c not in originales_cols]
        first_new = [c for c in ["matricula", "P.K."] if c in nuevas]
        tail_new = [c for c in nuevas if c not in first_new]
        cols = [c for c in originales_cols if c in dfx.columns] + first_new + tail_new
        return dfx[cols]
    return _reordenar(df_localizados), _reordenar(df_restantes)
