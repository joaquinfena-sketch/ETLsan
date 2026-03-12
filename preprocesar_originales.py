#! -*- coding: utf-8 -*-
"""
Script de preprocesado ONE-SHOT para los Excels originales.

Objetivo:
- Recorrer todas las carpetas de provincias bajo CARPETA_SANCIONES.
- Para cada Excel:
    - Detectar dinámicamente la fila de cabecera (donde están "Num. Expediente", "Vía"...).
    - Leer el Excel usando esa fila como cabecera.
    - Eliminar solo columnas claramente "basura" (Unnamed/vacías), sin tocar datos reales.
    - Sobrescribir el propio archivo con la versión limpia.
    - (Opcional) Generar un CSV solo con la columna 'Vía' para análisis.

Este script está pensado para ejecutarse manualmente una vez
antes de lanzar el ETL principal.
"""

from pathlib import Path

import pandas as pd

from appSanciones.utils.rutas import CARPETA_SANCIONES, EXTENSIONES_EXCEL


# Si True, genera junto a cada Excel un CSV con solo la columna 'Vía'
GENERAR_CSV_VIA = True


def es_excel_original(path: Path) -> bool:
    """
    Decide si un archivo es un Excel "original" a preprocesar.
    Aquí simplemente comprobamos la extensión, pero podrías
    añadir más lógica si fuese necesario.
    """
    return path.is_file() and path.suffix.lower() in EXTENSIONES_EXCEL


def _detectar_fila_cabecera(ruta_xlsx: Path, max_filas: int = 40) -> int | None:
    """
    Intenta detectar en qué fila están las cabeceras reales buscando
    columnas como 'Num. Expediente' y 'Vía' (o variantes).

    Devuelve el índice de fila (0-based) a usar como header,
    o None si no se puede detectar.
    """
    df_raw = pd.read_excel(ruta_xlsx, header=None, nrows=max_filas, engine="openpyxl")

    for idx, row in df_raw.iterrows():
        # Convertimos todo a string para evitar errores de .lower() sobre floats/NaN
        valores = row.astype(str).str.strip()
        valores_norm = [str(v).lower().replace("í", "i") for v in valores]

        tiene_expediente = any("num. expediente" in v or "nº expediente" in v for v in valores_norm)
        tiene_via = any(v == "via" for v in valores_norm)

        if tiene_expediente and tiene_via:
            return idx

    return None


def preprocesar_excel(ruta_xlsx: Path) -> None:
    """
    Lee un Excel detectando dinámicamente la fila de cabecera,
    limpia columnas basura y sobrescribe el archivo.
    Opcionalmente genera un CSV con la columna 'Vía'.
    """
    print(f"[PREPROCESO] Leyendo: {ruta_xlsx}")

    header_row = _detectar_fila_cabecera(ruta_xlsx)
    if header_row is None:
        print(f"[PREPROCESO] Aviso: no se ha podido detectar fila de cabecera en {ruta_xlsx}; se usa la primera fila.")
        header_row = 0

    df = pd.read_excel(ruta_xlsx, header=header_row, engine="openpyxl")

    if df.shape[1] == 0:
        print(f"[PREPROCESO] Aviso: {ruta_xlsx} no tiene columnas tras la lectura; se omite.")
        return

    # Normalizar nombres de columnas (strip)
    df.columns = [str(c).strip() for c in df.columns]

    # Eliminar columnas completamente vacías o con nombre 'Unnamed: ...'
    cols_a_eliminar = []
    for c in df.columns:
        if str(c).startswith("Unnamed:"):
            cols_a_eliminar.append(c)
            continue
        if df[c].isna().all():
            cols_a_eliminar.append(c)

    if cols_a_eliminar:
        df = df.drop(columns=cols_a_eliminar)

    # Sobrescribir el propio archivo con la versión limpia
    df.to_excel(ruta_xlsx, index=False)
    print(f"[PREPROCESO] Sobrescrito (limpio): {ruta_xlsx}")

    # Opcional: generar CSV solo con la columna 'Vía' si existe
    if GENERAR_CSV_VIA:
        col_via = None
        for c in df.columns:
            nombre_norm = str(c).strip().lower().replace("í", "i")
            if nombre_norm == "via":
                col_via = c
                break

        if col_via is not None:
            ruta_csv = ruta_xlsx.with_name(ruta_xlsx.stem + "_via.csv")
            df[[col_via]].to_csv(
                ruta_csv,
                index=False,
                sep=";",
                encoding="utf-8-sig",
            )
            print(f"[PREPROCESO] CSV de 'Vía' generado: {ruta_csv}")
        else:
            print(f"[PREPROCESO] Aviso: no se encontró columna 'Vía' en {ruta_xlsx}")


def recorrer_provincias() -> None:
    """
    Recorre todas las carpetas dentro de CARPETA_SANCIONES
    y preprocesa los Excels encontrados.
    """
    base = CARPETA_SANCIONES
    if not base.exists():
        print(f"[PREPROCESO] ERROR: No existe CARPETA_SANCIONES: {base}")
        return

    print(f"[PREPROCESO] Carpeta base de sanciones: {base}")

    for carpeta_provincia in base.iterdir():
        if not carpeta_provincia.is_dir():
            continue

        print(f"\n[PREPROCESO] Provincia/carpeta: {carpeta_provincia.name}")

        # Procesar todos los Excels de la carpeta (independientemente del nombre)
        for ruta_xlsx in carpeta_provincia.iterdir():
            if es_excel_original(ruta_xlsx):
                try:
                    preprocesar_excel(ruta_xlsx)
                except Exception as exc:
                    print(f"[PREPROCESO] ERROR procesando {ruta_xlsx}: {exc}")


if __name__ == "__main__":
    recorrer_provincias()

