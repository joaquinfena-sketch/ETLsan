# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 14:00:13 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
"""
procesos/recorrido.py

Funciones para recorrer las carpetas de provincias y
detectar archivos Excel originales.
"""

from pathlib import Path

from utils.rutas import CARPETA_SANCIONES, es_excel_valido


def obtener_carpetas_provincia():
    """
    Devuelve una lista de carpetas (Path) dentro de CARPETA_SANCIONES.
    Cada carpeta se considera una provincia.
    """
    if not CARPETA_SANCIONES.exists():
        print(f"[ERROR] No existe la carpeta base: {CARPETA_SANCIONES}")
        return []

    carpetas = [p for p in CARPETA_SANCIONES.iterdir() if p.is_dir()]
    return carpetas


def obtener_excels_provincia(carpeta_provincia: Path):
    """
    Devuelve una lista de archivos Excel válidos dentro de una carpeta provincial.
    """
    excels = [
        f for f in carpeta_provincia.iterdir()
        if f.is_file() and es_excel_valido(f)
    ]
    return excels
