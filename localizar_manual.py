#! -*- coding: utf-8 -*-
"""
Script auxiliar para localización manual de coordenadas.

Uso previsto:
- Tener en la carpeta CARPETA_SANCIONES varios Excels (uno por provincia, por ejemplo),
  ya depurados y listos para localizar.
- Ejecutar SOLO el paso de localización contra la BD, SIN pasar parámetros al script.

Qué hace (modo por defecto, sin argumentos):
- Recorre todos los .xlsx directamente dentro de CARPETA_SANCIONES (no subcarpetas).
- Para cada archivo:
    - Si ya tiene columnas 'latitud' y 'longitud', lo salta.
    - Deduce la provincia a partir del nombre del archivo (Córdoba, Sevilla, etc.).
    - Detecta la columna de 'Vía' igual que en el pipeline ETL.
    - Llama a localizar_y_enriquecer(...) para obtener latitud/longitud, motivos, etc.
    - Sobrescribe el MISMO archivo con los datos enriquecidos.

También se mantiene un modo opcional:
- python localizar_manual.py NOMBRE_O_RUTA_EXCEL [PROVINCIA]
  para localizar solo un archivo concreto.
"""

from pathlib import Path
import sys

import pandas as pd
from dotenv import load_dotenv

# Cargar variables de entorno (.env) igual que en main.py
BASE_DIR = Path(__file__).resolve().parent
# .env está dentro de la carpeta de paquete appSanciones
load_dotenv(BASE_DIR / "appSanciones" / ".env")

# Asegurar imports del paquete local
from appSanciones.enrich.db_lookup import get_engine, localizar_y_enriquecer
from appSanciones.utils.rutas import CARPETA_SANCIONES


_PROVINCIAS = [
    "Almería",
    "Cádiz",
    "Córdoba",
    "Granada",
    "Huelva",
    "Jaén",
    "Málaga",
    "Sevilla",
    "Ceuta",
]


def _deducir_provincia_desde_nombre(nombre: str) -> str | None:
    """
    Intenta deducir la provincia a partir del NOMBRE DEL ARCHIVO.
    Busca cadenas como 'Córdoba', 'Sevilla', etc. dentro del nombre.
    """
    nombre_norm = nombre.lower()
    for prov in _PROVINCIAS:
        if prov.lower() in nombre_norm:
            return prov
    return None


def _encontrar_columna_via(df: pd.DataFrame, nombre_columna: str = "Vía") -> str | None:
    """
    Versión local de la lógica de pipeline para encontrar la columna 'Vía'
    de forma tolerante (Vía, VIA, Via, sin tilde).
    """
    if nombre_columna in df.columns:
        return nombre_columna

    objetivo = nombre_columna.strip().lower().replace("í", "i")
    for col in df.columns:
        col_norm = str(col).strip().lower().replace("í", "i")
        if col_norm == objetivo:
            return col

    return None


def localizar_archivo(ruta_excel: Path, provincia: str | None = None, sobrescribir: bool = False) -> None:
    """
    Ejecuta SOLO la fase de localización sobre un Excel.

    Si sobrescribir=True, combina localizados + restantes
    y escribe TODO en el mismo archivo.
    """
    if provincia is None:
        provincia = _deducir_provincia_desde_nombre(ruta_excel.name) or ruta_excel.parent.name

    print(f"[LOCALIZAR] Provincia deducida: {provincia}")
    print(f"[LOCALIZAR] Leyendo: {ruta_excel}")

    df = pd.read_excel(ruta_excel)

    col_via = _encontrar_columna_via(df, "Vía")
    if col_via is None:
        print(f"[LOCALIZAR] ERROR: No se encuentra columna 'Vía' en {ruta_excel}")
        print(f"[LOCALIZAR] Columnas disponibles: {list(df.columns)}")
        return

    engine = get_engine()

    df_localizados, df_restantes = localizar_y_enriquecer(
        df,
        columna_via=col_via,
        provincia=provincia,
        engine=engine,
    )

    if sobrescribir:
        # Unimos localizados y restantes; mantienen todas las columnas
        df_enriquecido = pd.concat([df_localizados, df_restantes], ignore_index=True)
        df_enriquecido.to_excel(ruta_excel, index=False)
        print(f"[LOCALIZAR] Sobrescrito con coordenadas: {ruta_excel}")
    else:
        ruta_localizados = ruta_excel.with_name(ruta_excel.stem + "_localizados_manual.xlsx")
        ruta_restantes = ruta_excel.with_name(ruta_excel.stem + "_restantes_manual.xlsx")

        df_localizados.to_excel(ruta_localizados, index=False)
        df_restantes.to_excel(ruta_restantes, index=False)

        print(f"[LOCALIZAR] Guardado: {ruta_localizados}")
        print(f"[LOCALIZAR] Guardado: {ruta_restantes}")


def main():
    # MODO 1: sin argumentos -> procesar todos los .xlsx en CARPETA_SANCIONES (todas las subcarpetas)
    if len(sys.argv) == 1:
        base = CARPETA_SANCIONES
        if not base.exists():
            print(f"[LOCALIZAR] ERROR: No existe CARPETA_SANCIONES: {base}")
            sys.exit(1)

        print(f"[LOCALIZAR] Procesando todos los .xlsx bajo: {base}")

        # Recorremos recursivamente todas las subcarpetas buscando .xlsx
        for ruta_excel in base.rglob("*.xlsx"):
            if not ruta_excel.is_file():
                continue

            print(f"\n[LOCALIZAR] Archivo: {ruta_excel}")
            # Si ya tiene latitud y longitud, lo saltamos
            df_tmp = pd.read_excel(ruta_excel, nrows=5)
            cols_lower = [str(c).strip().lower() for c in df_tmp.columns]
            if "latitud" in cols_lower and "longitud" in cols_lower:
                print("[LOCALIZAR] Ya tiene columnas latitud/longitud. Se omite.")
                continue

            localizar_archivo(ruta_excel, provincia=None, sobrescribir=True)

        return

    # MODO 2: con argumentos -> comportamiento anterior (un solo archivo)
    if len(sys.argv) < 2:
        print("Uso: python localizar_manual.py [SIN ARGUMENTOS]  o  NOMBRE_O_RUTA_EXCEL [PROVINCIA]")
        sys.exit(1)

    arg = sys.argv[1]
    ruta = Path(arg)

    # Si el argumento no es una ruta absoluta ni existe en cwd,
    # lo buscamos recursivamente bajo CARPETA_SANCIONES por nombre de archivo.
    if not ruta.is_absolute() and not ruta.exists():
        candidatos = list(CARPETA_SANCIONES.rglob(ruta.name))
        if not candidatos:
            print(f"[LOCALIZAR] ERROR: No se encontró ningún archivo llamado '{ruta.name}' bajo {CARPETA_SANCIONES}")
            sys.exit(1)
        if len(candidatos) > 1:
            print(f"[LOCALIZAR] ERROR: Se encontraron varios archivos llamados '{ruta.name}'. Especifica la ruta completa.")
            for c in candidatos:
                print(f"  - {c}")
            sys.exit(1)
        ruta = candidatos[0]

    ruta = ruta.resolve()
    prov = sys.argv[2] if len(sys.argv) >= 3 else None

    if not ruta.exists():
        print(f"[LOCALIZAR] ERROR: No existe el archivo: {ruta}")
        sys.exit(1)

    localizar_archivo(ruta, provincia=prov, sobrescribir=True)


if __name__ == "__main__":
    main()

