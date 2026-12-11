"""Modelo de actividad graduada (no de spikes) sobre el conectoma.

    tau dv/dt = -v + gq * Σ signo_j W_ij r_j + gg * Σ G_ij (v_j - v_i) + reposo + I + ruido
    r = tanh(max(v, 0))

Supuestos que NO vienen del conectoma (cambiarlos cambia los resultados):
  * las neuronas GABAérgicas listadas inhiben; las demás excitan;
  * las sinapsis químicas de las neuronas de tacto son inhibitorias
    (hipótesis de Chalfie et al. 1985 y Wicks et al. 1996).
"""
from dataclasses import dataclass

import numpy as np

from .conectoma import TACTO_ANTERIOR, TACTO_POSTERIOR

GABA = ["AVL", "DVB", "RIS", "RMED", "RMEL", "RMER", "RMEV"]


@dataclass
class Parametros:
    g_quimica: float = 1.0
    g_gap: float = 1.0
    tau_s: float = 0.02
    reposo: float = 0.1
    ruido: float = 0.004
    tacto_inhibitorio: bool = True


class Cerebro:
    def __init__(self, conectoma, params=None, semilla=0):
        self.c = conectoma
        self.p = params or Parametros()
        self.rng = np.random.default_rng(semilla)
        signo = np.ones(len(conectoma.nombres))
        for i, nombre in enumerate(conectoma.nombres):
            if nombre in GABA or (nombre[:2] in ("DD", "VD") and nombre[2:].isdigit()):
                signo[i] = -1
        if self.p.tacto_inhibitorio:
            signo[conectoma.ids(TACTO_ANTERIOR + TACTO_POSTERIOR)] = -1
        total = conectoma.Q.sum(1) + conectoma.G.sum(1)
        total[total == 0] = 1
        self.W = conectoma.Q * signo[None, :] / total[:, None]
        self.G = conectoma.G / total[:, None]
        self.g_total = self.G.sum(1)
        self.v = np.full(len(signo), self.p.reposo)

    @property
    def r(self):
        return np.tanh(np.maximum(self.v, 0))

    def paso(self, dt, entrada=None):
        p = self.p
        dv = (-self.v + p.g_quimica * (self.W @ self.r)
              + p.g_gap * (self.G @ self.v - self.g_total * self.v) + p.reposo)
        if entrada is not None:
            dv += entrada
        self.v += dt / p.tau_s * dv + p.ruido * np.sqrt(dt / p.tau_s) * self.rng.standard_normal(len(self.v))
