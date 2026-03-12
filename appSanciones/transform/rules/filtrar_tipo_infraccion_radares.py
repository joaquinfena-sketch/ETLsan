import pandas as pd

NOMBRE = "Cribado (Tipo de Infracción: no válidas para PK)"


_PALABRAS_CLAVE = (
    "ARROJAR OBJETOS",
    "AURICULARES",
    "CONDUCIR CON PERMISO QUE NO HABILITA",
    "ITV CADUCADA",
    "ITV DESFAVORABLE",
    "ITV NEGATIVA",
    "LLEGAR DETECTOR (PUNTOS)",
    "MENOR ASIENTO DELANTERO",
    "NO OBEDECER ÓRDENES AGENTE (PUNTOS)",
    "PARADAS-ESTACIONAMIENTOS",
    "SEMÁFORO ROJO (PUNTOS)",
    "SOA CARECER DE SEGURO",
    "SOA CIRCULAR SIN SEGURO",
)


def _encontrar_columna_tipo_infraccion(df: pd.DataFrame) -> str | None:
    """
    Localiza la columna de 'Tipo de Infracción' de forma tolerante.
    """
    objetivo = "tipo de infraccion"
    for col in df.columns:
        col_norm = str(col).strip().lower().replace("ó", "o").replace("í", "i")
        if objetivo in col_norm:
            return col
    return None


def aplicar(df: pd.DataFrame, columna_via: str, **kwargs):
    """
    Descarta filas cuyo 'Tipo de Infracción' contiene alguna de las
    infracciones no válidas para localización (ITV, SOA, etc.).

    Devuelve:
      - df_pasan: resto de filas
      - df_desc: filas descartadas
      - motivo: 'infracciones_no_validas'
    """
    df = df.copy()

    col_tipo = _encontrar_columna_tipo_infraccion(df)
    if col_tipo is None:
        # Si no encontramos la columna, no tocamos nada en este cribado
        return df, df.iloc[0:0].copy(), None

    serie = df[col_tipo].astype(str).str.upper()

    # Construimos un patrón OR sencillo con las palabras clave (también en mayúsculas)
    palabras_upper = [p.upper() for p in _PALABRAS_CLAVE]
    patron = "|".join(palabras_upper)
    mask_desc = serie.str.contains(patron, case=False, regex=True, na=False)

    df_desc = df[mask_desc].copy()
    df_pasan = df[~mask_desc].copy()

    return df_pasan, df_desc, "infracciones_no_validas"

