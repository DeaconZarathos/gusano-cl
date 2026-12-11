#!/usr/bin/env python3
"""¿Importa el cableado real? Conectoma vs. versiones barajadas y ablaciones.

Solo necesita numpy (no usa el SDK). Recorre una rejilla de parámetros para que
el resultado no dependa de un ajuste elegido a mano.

    python analisis.py                  # 100 barajados
"""
import argparse
import itertools

import numpy as np

from gusano.conectoma import Conectoma, MANDO_ADELANTE, MANDO_ATRAS, TACTO_ANTERIOR, TACTO_POSTERIOR
from gusano.modelo import Cerebro, Parametros

REJILLA = list(itertools.product([0.5, 1.0, 1.5, 2.0], [0.5, 1.0, 1.5, 2.0], [0.05, 0.1, 0.2]))


def respuesta(c, params, neuronas_tacto, lectura, dt=0.002):
    """Cambio en (adelante - atrás) durante 0,3 s tras tocar; >0 = avanza."""
    cerebro = Cerebro(c, params)
    atras, adelante = (
        (c.ids(MANDO_ATRAS), c.ids(MANDO_ADELANTE)) if lectura == "mando"
        else (c.motoras(("VA", "DA")), c.motoras(("VB", "DB"))))
    for _ in range(250):
        cerebro.paso(dt)
    base = cerebro.r[adelante].mean() - cerebro.r[atras].mean()
    entrada = np.zeros(len(cerebro.v))
    entrada[c.ids(neuronas_tacto)] = 1.5
    total = 0.0
    for k in range(150):
        cerebro.paso(dt, entrada if k < 100 else None)
        total += cerebro.r[adelante].mean() - cerebro.r[atras].mean() - base
    return total / 150


def puntuar(c, tacto_inhibitorio, lectura):
    """Fracción de la rejilla donde ambos reflejos van en la dirección correcta."""
    ok_a = ok_p = ambos = 0
    for gq, gg, reposo in REJILLA:
        p = Parametros(g_quimica=gq, g_gap=gg, reposo=reposo, ruido=0.0, tacto_inhibitorio=tacto_inhibitorio)
        a = respuesta(c, p, TACTO_ANTERIOR, lectura) < -2e-4
        b = respuesta(c, p, TACTO_POSTERIOR, lectura) > 2e-4
        ok_a, ok_p, ambos = ok_a + a, ok_p + b, ambos + (a and b)
    n = len(REJILLA)
    return np.array([ok_a / n, ok_p / n, ambos / n])


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--barajados", type=int, default=100)
    n = arg.parse_args().barajados
    redes = [Conectoma(barajar_semilla=s) for s in range(n)]
    for lectura, inhibitorio in (("mando", True), ("mando", False), ("motoras", True)):
        print(f"\n=== Lectura: {lectura} | sinapsis de tacto {'inhibitorias' if inhibitorio else 'excitatorias'} ===")
        print(f"{'':26s}{'anterior→atrás':>16s}{'posterior→adel.':>17s}{'ambos':>8s}")
        fila = lambda nombre, x: print(f"{nombre:26s}{x[0]:16.0%}{x[1]:17.0%}{x[2]:8.0%}", flush=True)
        real = puntuar(Conectoma(), inhibitorio, lectura)
        fila("conectoma real", real)
        nulos = np.array([puntuar(r, inhibitorio, lectura) for r in redes])
        fila(f"barajados (media de {n})", nulos.mean(0))
        p = (1 + (nulos[:, 2] >= real[2]).sum()) / (n + 1)
        print(f"p empírico (barajados >= real, 'ambos'): {p:.3f}")
        for ablacion in (["AVA"], ["AVD"], ["AVB"], ["PVC"]):
            fila(f"sin {ablacion[0]}", puntuar(Conectoma(ablacion=ablacion), inhibitorio, lectura))


if __name__ == "__main__":
    main()
