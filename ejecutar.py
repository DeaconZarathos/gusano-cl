#!/usr/bin/env python3
"""Gusano en bucle cerrado, en el simulador de Cortical Labs o en un CL1.

    python ejecutar.py                      # simulador local
    python ejecutar.py --rapido             # simulador, tiempo acelerado
    python ejecutar.py --entorno cl1        # en el CL1 (estimula tejido vivo)
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent


def argumentos():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--entorno", choices=["auto", "local", "cl1"], default="auto")
    a.add_argument("--modo", choices=["directo", "hibrido"], default="directo")
    a.add_argument("--ensayos", type=int, default=20, help="ensayos por condición")
    a.add_argument("--semilla", type=int, default=1)
    a.add_argument("--barajar", type=int, help="control: conectoma barajado con esta semilla")
    a.add_argument("--ablacion", nargs="*", default=[], help="p. ej. AVA AVD")
    a.add_argument("--espejo", action="store_true", help="intercambia las zonas de lectura")
    a.add_argument("--rapido", action="store_true", help="solo local")
    a.add_argument("--sin-grabar", action="store_true")
    a.add_argument("--salida", default=str(RAIZ / "resultados"))
    return a.parse_args()


def main():
    a = argumentos()
    if a.rapido:
        os.environ["CL_SDK_ACCELERATED_TIME"] = "1"
    # El simulador crea un subproceso que debe poder importar `gusano`.
    os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, [str(RAIZ), os.environ.get("PYTHONPATH")]))

    import cl
    es_simulador = hasattr(cl, "sim")        # cl.sim no existe en el CL1
    entorno = a.entorno if a.entorno != "auto" else ("local" if es_simulador else "cl1")
    if entorno == "cl1" and es_simulador:
        sys.exit("Pediste CL1, pero la librería `cl` instalada es el simulador.")
    if entorno == "local" and not es_simulador:
        sys.exit("Pediste local, pero esta es la librería del CL1 y estimularía tejido vivo.")
    if entorno == "cl1" and a.modo == "directo" and (a.barajar is not None or a.ablacion):
        sys.exit("En CL1 modo directo no hay conectoma: --barajar y --ablacion no aplican.")
    if entorno == "cl1" and a.rapido:
        sys.exit("--rapido solo existe en el simulador.")

    if entorno == "local":
        if a.modo == "directo":
            cl.sim.set_simulator_data_source("gusano.tejido:crear_gusano", config={
                "semilla": a.semilla, "barajar": a.barajar, "ablacion": a.ablacion, "espejo": a.espejo})
        else:
            cl.sim.set_simulator_data_source("gusano.tejido:crear_relevo", config={
                "semilla": a.semilla, "espejo": a.espejo})

    from gusano import protocolo
    from gusano.experimento import ejecutar, resumir

    carpeta = Path(a.salida)
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = f"{time.strftime('%Y%m%d_%H%M%S')}_{entorno}_{a.modo}"
    print(f"Entorno: {entorno.upper()} | modo: {a.modo} | {a.ensayos} ensayos por condición")

    with cl.open() as neurons:
        grabacion = None
        if not a.sin_grabar:
            grabacion = neurons.record(file_suffix="gusano", file_location=str(carpeta),
                                       include_raw_samples=False)
        try:
            ensayos = ejecutar(neurons, ensayos=a.ensayos, semilla=a.semilla, modo=a.modo,
                               espejo=a.espejo, barajar=a.barajar, ablacion=a.ablacion)
        finally:
            if grabacion:
                grabacion.stop()

    resumen = resumir(ensayos, a.semilla)
    atras, adelante = protocolo.lectura(a.espejo)
    canales = {"atras": atras, "adelante": adelante,
               "tacto": {k: list(v) for k, v in protocolo.SENSORIAL.items()}}
    sesion = {"entorno": entorno, "config": vars(a), "canales": canales, "resumen": resumen, "ensayos": ensayos}
    (carpeta / f"{nombre}.json").write_text(json.dumps(sesion))
    plantilla = (RAIZ / "gusano" / "visor.html").read_text(encoding="utf-8")
    visor = carpeta / f"{nombre}.html"
    visor.write_text(plantilla.replace("/*DATOS*/null", json.dumps(sesion)), encoding="utf-8")
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    print(f"\nDemo visual: {visor}")


if __name__ == "__main__":
    main()
