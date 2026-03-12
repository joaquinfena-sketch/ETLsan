# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 14:05:48 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
"""
utilidades/estadisticas.py

Funciones para imprimir estadísticas por consola.
Se usarán después de cada cribado y en distintos puntos del proceso,
por eso están en un módulo independiente.
"""


def imprimir_inicio_provincia(provincia: str):
    print(f"\n[{provincia}] --- INICIO ---")


def imprimir_fin_provincia(provincia: str):
    print(f"[{provincia}] --- FIN ---")


def imprimir_sin_archivos(provincia: str):
    print(f"[{provincia}] No hay archivos Excel. Se omite.")


def imprimir_archivo_detectado(provincia: str, nombre_archivo: str):
    print(f"[{provincia}] Procesando: {nombre_archivo}")


def imprimir_resumen_cribado(
    provincia: str,
    archivo: str,
    nombre_cribado: str,
    antes: int,
    pasan: int,
    descartan: int,
    descartados_acumulados: int = None
):
    """
    Imprime un resumen estándar tras un cribado.

    Parámetros:
    - antes: filas antes de aplicar el cribado
    - pasan: filas que siguen vivas tras el cribado
    - descartan: filas descartadas SOLO en este paso
    - descartados_acumulados: si lo pasas, imprime también el total acumulado
    """
    porcentaje = (descartan / antes * 100) if antes else 0.0

    mensaje = (
        f"[{provincia} | {archivo}] {nombre_cribado}: "
        f"antes={antes}, pasan={pasan}, descartan={descartan} ({porcentaje:.1f}%)"
    )

    if descartados_acumulados is not None:
        mensaje += f", descartados_acum={descartados_acumulados}"

    print(mensaje)


def imprimir_resumen_final_archivo(
    provincia: str,
    archivo: str,
    total: int,
    filtrados: int,
    descartados: int
):
    """
    Resumen final de un archivo (al terminar todos los cribados).
    """
    porcentaje_desc = (descartados / total * 100) if total else 0.0
    print(
        f"[{provincia} | {archivo}] FINAL: total={total}, "
        f"filtrados={filtrados}, descartados={descartados} ({porcentaje_desc:.1f}%)"
    )
