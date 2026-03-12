# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 13:01:12 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
"""
config/rutas.py

Configuración de rutas del proyecto.

Estructura esperada en el Escritorio:
Escritorio/
└── Sanciones/
    ├── Cádiz/
    ├── Córdoba/
    ├── Granada/
    ├── Huelva/
    ├── Jaén/
    ├── Málaga/
    ├── Almería/
    └── Sevilla/

Dentro de cada carpeta provincial hay uno o varios Excel originales.
En esa misma carpeta se crearán los archivos:
- <nombre_original>_filtrados.xlsx
- <nombre_original>_descartados.xlsx
"""

from pathlib import Path


# ---------------------------
# RUTAS BASE (DINÁMICAS)
# ---------------------------

# Carpeta del usuario (dinámica, sin hardcodear perfil)
CARPETA_USUARIO = Path.home()

# Escritorio (dinámico: funciona en la mayoría de equipos)
# Nota: si en algún equipo el Escritorio está redirigido o tiene otro nombre,
# se ajusta aquí una sola vez.
ESCRITORIO = CARPETA_USUARIO / "Desktop"

# Carpeta raíz del proyecto de datos
CARPETA_SANCIONES = ESCRITORIO / "Sanciones"


# ---------------------------
# PATRONES DE ARCHIVOS
# ---------------------------

# Extensiones de Excel que consideraremos como "originales"
EXTENSIONES_EXCEL = (".xlsx", ".xlsm", ".xls")

# Si quieres IGNORAR archivos temporales de Excel como "~$archivo.xlsx"
PREFIJOS_IGNORAR = ("~$",)


# ---------------------------
# SUFIJOS DE SALIDA
# ---------------------------

SUFIJO_FILTRADOS = "_filtrados"
SUFIJO_DESCARTADOS = "_descartados"


# ---------------------------
# FUNCIONES DE APOYO
# ---------------------------

def es_excel_valido(ruta_archivo: Path) -> bool:
    """
    Devuelve True si el archivo parece un Excel original válido:
    - tiene extensión de Excel
    - no es temporal tipo "~$..."
    """
    if ruta_archivo.name.startswith(PREFIJOS_IGNORAR):
        return False
    return ruta_archivo.suffix.lower() in EXTENSIONES_EXCEL


def ruta_salida_filtrados(ruta_original: Path) -> Path:
    """
    Genera la ruta de salida del archivo filtrado, en la MISMA carpeta
    que el original, con el sufijo '_filtrados' y extensión .xlsx.
    """
    return ruta_original.with_name(ruta_original.stem + SUFIJO_FILTRADOS + ".xlsx")


def ruta_salida_descartados(ruta_original: Path) -> Path:
    """
    Genera la ruta de salida del archivo descartado, en la MISMA carpeta
    que el original, con el sufijo '_descartados' y extensión .xlsx.
    """
    return ruta_original.with_name(ruta_original.stem + SUFIJO_DESCARTADOS + ".xlsx")

def ruta_salida_localizados(ruta_excel):
    # mismo esquema que uses para filtrados
    return ruta_excel.with_name(ruta_excel.stem + "_localizados.xlsx")
