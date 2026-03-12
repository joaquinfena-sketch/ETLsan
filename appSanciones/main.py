# -*- coding: utf-8 -*-
"""
Created on Wed Feb  4 13:05:01 2026

@author: Joaquin_tmp
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from etl.batch import obtener_carpetas_provincia, obtener_excels_provincia
from etl.pipeline import procesar_excel
from utils.temporizador import Temporizador
from utils.estadisticas import (
    imprimir_inicio_provincia,
    imprimir_fin_provincia,
    imprimir_sin_archivos,
    imprimir_archivo_detectado,
)
from enrich.db_lookup import get_engine


from etl.batch import obtener_carpetas_provincia, obtener_excels_provincia
from etl.pipeline import procesar_excel
from utils.temporizador import Temporizador
from utils.estadisticas import (
    imprimir_inicio_provincia,
    imprimir_fin_provincia,
    imprimir_sin_archivos,
    imprimir_archivo_detectado,
)
from enrich.db_lookup import get_engine
engine = get_engine()



def main():
    t_global = Temporizador("Ejecución completa")
    t_global.iniciar()

    carpetas = obtener_carpetas_provincia()
    print(f"[INFO] Provincias detectadas: {len(carpetas)}")

    for carpeta in carpetas:
        provincia = carpeta.name
        imprimir_inicio_provincia(provincia)

        excels = obtener_excels_provincia(carpeta)

        if not excels:
            imprimir_sin_archivos(provincia)
            imprimir_fin_provincia(provincia)
            continue

        for ruta_excel in excels:
            imprimir_archivo_detectado(provincia, ruta_excel.name)
            procesar_excel(ruta_excel, provincia=provincia, columna_via="Vía", engine=engine)


        imprimir_fin_provincia(provincia)

    t_global.parar()

if __name__ == "__main__":
    main()
