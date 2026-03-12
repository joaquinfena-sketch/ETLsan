# -*- coding: utf-8 -*-
"""
Created on Mon Feb  2 13:05:27 2026

@author: Joaquin_tmp
"""

# -*- coding: utf-8 -*-
"""
utilidades/temporizador.py

Temporizador simple para medir tiempos de ejecución.
Pensado para usarse en distintas partes del proyecto.

Uso típico:
    t = Temporizador("Lectura de Excel")
    t.iniciar()
    ...
    t.parar()
"""

import time


class Temporizador:
    """
    Clase Temporizador.

    Permite medir el tiempo transcurrido entre iniciar() y parar().
    Al parar, imprime por consola el tiempo empleado.
    """

    def __init__(self, nombre: str = "Proceso"):
        """
        Parámetros
        ----------
        nombre : str
            Nombre del proceso o función que se está midiendo.
            Se mostrará en el mensaje por consola.
        """
        self.nombre = nombre
        self.tiempo_inicio = None
        self.tiempo_fin = None
        self.tiempo_total = None

    def iniciar(self):
        """Inicia el temporizador."""
        self.tiempo_inicio = time.perf_counter()

    def parar(self):
        """
        Detiene el temporizador, calcula el tiempo transcurrido
        e imprime el resultado por consola.
        """
        self.tiempo_fin = time.perf_counter()
        self.tiempo_total = self.tiempo_fin - self.tiempo_inicio

        self._imprimir_resultado()

        return self.tiempo_total

    def _imprimir_resultado(self):
        """Imprime el tiempo formateado por consola."""
        segundos = self.tiempo_total

        if segundos < 60:
            mensaje_tiempo = f"{segundos:.2f} segundos"
        else:
            minutos = int(segundos // 60)
            resto_segundos = segundos % 60
            mensaje_tiempo = f"{minutos} min {resto_segundos:.2f} s"

        print(f"[TIEMPO] {self.nombre}: {mensaje_tiempo}")
