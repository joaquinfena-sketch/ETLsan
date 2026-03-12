# -*- coding: utf-8 -*-
"""
Procesa un archivo Excel:
- Lee el original
- Aplica normalizaciones y cribados en orden
- Acumula descartados por motivo en Excels separados
- Al final:
    - intenta localizar (matricula + P.K. + lat/long)
    - guarda *_localizados.xlsx
    - lo no localizado se queda en *_filtrados.xlsx
"""

import pandas as pd

from appSanciones.utils.temporizador import Temporizador
from appSanciones.utils.estadisticas import (
    imprimir_resumen_cribado,
    imprimir_resumen_final_archivo,
)
from appSanciones.utils.rutas import (
    ruta_salida_filtrados,
    ruta_salida_descartados,
    ruta_salida_localizados,
)

from appSanciones.enrich.db_lookup import (
    get_engine,
    filtrar_por_patron_carretera,
    localizar_y_enriquecer,
)

# Reglas
from transform.rules.tiene_numero import aplicar as c_tiene_numero, NOMBRE as N_TIENE_NUMERO
from transform.rules.normalizar_espacios import aplicar as c_normalizar_espacios, NOMBRE as N_NORMALIZAR_ESPACIOS
from transform.rules.normalizar_pk import aplicar as c_normalizar_pk, NOMBRE as N_NORMALIZAR_PK
from transform.rules.normalizar_igual import aplicar as c_normalizar_igual, NOMBRE as N_NORMALIZAR_IGUAL
from transform.rules.cordoba_cp_a_co import aplicar as c_cp_a_co, NOMBRE as N_CP_A_CO
from transform.rules.normalizar_n_iv import aplicar as c_normalizar_n_iv, NOMBRE as N_NORMALIZAR_N_IV
from transform.rules.separar_numero_letras import aplicar as c_sep_num_letras, NOMBRE as N_SEP_NUM_LETRAS
from transform.rules.normalizar_guiones import aplicar as c_normalizar_guiones, NOMBRE as N_NORMALIZAR_GUIONES
from transform.rules.normalizar_espacio_tras_numero import (
    aplicar as c_normalizar_espacio_tras_numero,
    NOMBRE as N_NORMALIZAR_ESPACIO_TRAS_NUMERO
)
from transform.rules.eliminar_comas_no_numericas import aplicar as c_quitar_comas, NOMBRE as N_QUITAR_COMAS
from transform.rules.regex_sin_pk import aplicar as c_regex_sin_pk, NOMBRE as N_REGEX_SIN_PK
from transform.rules.filtrar_tipo_infraccion_radares import (
    aplicar as c_filtrar_radares,
    NOMBRE as N_FILTRAR_RADARES,
)


def _encontrar_columna_via(df: pd.DataFrame, nombre_columna: str):
    """
    Busca la columna de 'Vía' de forma tolerante (Vía, VIA, Via).
    """
    if nombre_columna in df.columns:
        return nombre_columna

    objetivo = nombre_columna.strip().lower().replace("í", "i")
    for col in df.columns:
        col_norm = str(col).strip().lower().replace("í", "i")
        if col_norm == objetivo:
            return col

    return None


def procesar_excel(ruta_excel, provincia: str, columna_via: str = "Vía", engine=None):
    """
    Procesa un único archivo Excel de una provincia.
    """
    if engine is None:
        engine = get_engine()

    nombre_archivo = ruta_excel.name

    t_total = Temporizador(f"{provincia} | {nombre_archivo} | total")
    t_total.iniciar()

    # 1) Lectura
    df = pd.read_excel(ruta_excel)

    col_via = _encontrar_columna_via(df, columna_via)
    if col_via is None:
        print(f"[{provincia} | {nombre_archivo}] [ERROR] No se encuentra la columna '{columna_via}'.")
        print(f"[{provincia} | {nombre_archivo}] Columnas disponibles: {list(df.columns)}")
        return

    total_inicial = len(df)
    df_activo = df.copy()

    # Acumulador descartes por motivo (motivo -> df)
    descartes_por_motivo = {}

    # Pipeline (ordenado)
    pipeline_cribados = [
        # 0) Cribado por Tipo de Infracción (infracciones no válidas para localización)
        (N_FILTRAR_RADARES, c_filtrar_radares),

        (N_NORMALIZAR_IGUAL, c_normalizar_igual),
        (N_NORMALIZAR_ESPACIO_TRAS_NUMERO, c_normalizar_espacio_tras_numero),
        (N_NORMALIZAR_ESPACIOS, c_normalizar_espacios),
        (N_NORMALIZAR_N_IV, c_normalizar_n_iv),

        # Solo Córdoba
        (N_CP_A_CO, c_cp_a_co) if provincia == "Córdoba"
        else ("(skip) CP->CO", lambda df, col: (df, df.iloc[0:0].copy(), None, {"modificados": 0})),

        (N_SEP_NUM_LETRAS, c_sep_num_letras),
        (N_TIENE_NUMERO, c_tiene_numero),
        (N_NORMALIZAR_PK, c_normalizar_pk),

        # Regex dinámico por provincia (usa engine ya creado)
        ("Cribado (sin regex)", lambda df, col: filtrar_por_patron_carretera(df, provincia, col, engine)),

        # Guiones (usa provincia)
        (N_NORMALIZAR_GUIONES, lambda df, col: c_normalizar_guiones(df, col, provincia=provincia)),

        # Puntuación numérica (comas/puntos)
        (N_QUITAR_COMAS, c_quitar_comas),

        # Sin PK (al final)
        (N_REGEX_SIN_PK, lambda df, col: c_regex_sin_pk(df, col, provincia=provincia)),
    ]

    descartados_acum = 0

    # 2) Aplicación de cribados
    for nombre_cribado, funcion_cribado in pipeline_cribados:
        t_cribado = Temporizador(f"{provincia} | {nombre_archivo} | {nombre_cribado}")
        t_cribado.iniciar()

        antes = len(df_activo)
        ret = funcion_cribado(df_activo, col_via)

        info = None
        if len(ret) == 3:
            df_activo, df_desc, motivo = ret
        elif len(ret) == 4:
            df_activo, df_desc, motivo, info = ret
        else:
            raise ValueError(f"El cribado '{nombre_cribado}' devolvió {len(ret)} valores (se esperaban 3 o 4).")

        if len(df_desc) > 0:
            df_desc = df_desc.copy()
            df_desc["motivo_descartado"] = motivo

            if motivo not in descartes_por_motivo:
                descartes_por_motivo[motivo] = df_desc
            else:
                descartes_por_motivo[motivo] = pd.concat(
                    [descartes_por_motivo[motivo], df_desc],
                    ignore_index=True
                )

            descartados_acum += len(df_desc)

        imprimir_resumen_cribado(
            provincia=provincia,
            archivo=nombre_archivo,
            nombre_cribado=nombre_cribado,
            antes=antes,
            pasan=len(df_activo),
            descartan=len(df_desc),
            descartados_acumulados=descartados_acum,
        )
        if info and "modificados" in info:
            print(f"[{provincia} | {nombre_archivo}] {nombre_cribado}: modificados={info['modificados']}")

        t_cribado.parar()

    # ------------------------------------------------------------------
    # 3) LOCALIZACIÓN (nuevo paso)  <<< AQUÍ ES DONDE VA >>>
    #    - crea df_localizados con columnas: matricula, P.K., latitud, longitud
    #    - lo no localizado se queda en df_activo (filtrados)
    # ------------------------------------------------------------------
    df_localizados, df_activo = localizar_y_enriquecer(
        df_activo,
        columna_via=col_via,
        provincia=provincia,
        engine=engine
    )

    # 4) Guardado de resultados

    # 4.1 Localizados
    df_localizados.to_excel(ruta_salida_localizados(ruta_excel), index=False)

    # 4.2 Filtrados (no localizados)
    df_activo.to_excel(ruta_salida_filtrados(ruta_excel), index=False)

    # 4.3 Un Excel por motivo de descarte
    base_desc = ruta_salida_descartados(ruta_excel)  # Path a *_descartados.xlsx
    for motivo, df_desc in descartes_por_motivo.items():
        if motivo == "no_tiene_numero":
            sufijo = "_sin_numero"
        elif motivo == "infracciones_no_validas":
            sufijo = "_infracciones_no_validas"
        else:
            sufijo = f"_{motivo}"
        ruta_out = base_desc.with_name(
            base_desc.stem.replace("_descartados", "") + sufijo + base_desc.suffix
        )
        df_desc.to_excel(ruta_out, index=False)

    total_descartados = sum(len(dfx) for dfx in descartes_por_motivo.values())

    imprimir_resumen_final_archivo(
        provincia=provincia,
        archivo=nombre_archivo,
        total=total_inicial,
        filtrados=len(df_activo),          # ojo: ahora son "filtrados no localizados"
        descartados=total_descartados,
    )

    t_total.parar()
