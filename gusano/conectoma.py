"""Carga del conectoma y construcción de sus controles (barajado y ablación)."""
import csv
from pathlib import Path

import numpy as np

CSV = Path(__file__).resolve().parent.parent / "datos" / "conectoma_neuronas.csv"

TACTO_ANTERIOR  = ["ALML", "ALMR", "AVM"]
TACTO_POSTERIOR = ["PLML", "PLMR"]
# Interneuronas de mando (Chalfie et al. 1985): hacia atrás y hacia adelante.
MANDO_ATRAS     = ["AVAL", "AVAR", "AVDL", "AVDR", "AVEL", "AVER"]
MANDO_ADELANTE  = ["AVBL", "AVBR", "PVCL", "PVCR"]


class Conectoma:
    def __init__(self, barajar_semilla=None, ablacion=()):
        with open(CSV, newline="") as f:
            filas = list(csv.DictReader(f))
        self.nombres = sorted({r["pre"] for r in filas} | {r["post"] for r in filas})
        self.indice = {n: i for i, n in enumerate(self.nombres)}
        n = len(self.nombres)

        quimicas = [(self.indice[r["pre"]], self.indice[r["post"]], float(r["peso"]))
                    for r in filas if r["tipo"] == "chem"]
        # Las uniones gap son simétricas: se guarda cada par una sola vez.
        gaps = [(self.indice[r["pre"]], self.indice[r["post"]], float(r["peso"]))
                for r in filas if r["tipo"] == "gap" and self.indice[r["pre"]] < self.indice[r["post"]]]

        if barajar_semilla is not None:
            # Control: se permutan los destinos. Cada neurona conserva cuántas
            # conexiones envía y sus pesos, pero ya no con quién.
            rng = np.random.default_rng(barajar_semilla)
            quimicas = self._barajar(quimicas, rng)
            gaps = self._barajar(gaps, rng)

        self.Q = np.zeros((n, n))   # Q[post, pre]
        self.G = np.zeros((n, n))   # simétrica
        for pre, post, w in quimicas:
            self.Q[post, pre] += w
        for a, b, w in gaps:
            if a != b:
                self.G[a, b] += w
                self.G[b, a] += w

        for nombre in ablacion:     # ablación "láser" in silico
            claves = [x for x in self.nombres if x == nombre or x in (nombre + "L", nombre + "R")]
            if not claves:
                raise ValueError(f"Neurona desconocida: {nombre}")
            for x in claves:
                i = self.indice[x]
                self.Q[i, :] = self.Q[:, i] = self.G[i, :] = self.G[:, i] = 0

    @staticmethod
    def _barajar(aristas, rng):
        destinos = rng.permutation([a[1] for a in aristas])
        return [(a[0], int(d), a[2]) for a, d in zip(aristas, destinos)]

    def ids(self, nombres):
        return [self.indice[x] for x in nombres]

    def motoras(self, prefijos):
        return [i for i, x in enumerate(self.nombres) if x[:2] in prefijos and x[2:].isdigit()]
