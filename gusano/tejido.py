"""Tejidos virtuales para el simulador de Cortical Labs. NO se usan en un CL1.

El simulador estándar no responde a la estimulación; estas fuentes sí.
"""
import numpy as np
from cl.sim import DataSourceBatch, DataSourceSpike, SimulatorDataSource, SimulatorDataSourceMetadata

from . import protocolo as P
from .conectoma import Conectoma, MANDO_ADELANTE, MANDO_ATRAS
from .modelo import Cerebro

# Electrodo virtual: Hz = HZ_REPOSO + GANANCIA_HZ * (actividad - actividad en reposo).
# La ganancia amplifica cambios pequeños del modelo; no tiene base biológica.
HZ_REPOSO, GANANCIA_HZ = 20, 1500

FPS = 25_000
PASO = 25                           # 1 ms


class _Base(SimulatorDataSource):
    def __init__(self, semilla=0):
        self.rng = np.random.default_rng(semilla)
        self.pendientes = []        # (timestamp, canal, corriente)
        self.resto = 0

    @property
    def metadata(self):
        return SimulatorDataSourceMetadata(channel_count=64, duration_frames=None, seekable=False)

    def on_stim(self, stim):
        amplitud = max((abs(i) for i in stim.phase_currents_uA), default=1.0)
        self.pendientes.append((stim.timestamp, stim.channel, amplitud))

    def _vencidos(self, hasta):
        listos = [s for s in self.pendientes if s[0] < hasta]
        self.pendientes = [s for s in self.pendientes if s[0] >= hasta]
        return listos

    def read(self, from_timestamp, frame_count):
        spikes = []
        fin = from_timestamp + frame_count
        for t in range(from_timestamp, fin, PASO):
            n = min(PASO, fin - t)
            for canal, hz in self.tasas(self._vencidos(t + n), n / FPS):
                if self.rng.random() < hz * n / FPS:
                    spikes.append(DataSourceSpike(timestamp=t + int(self.rng.integers(n)), channel=canal))
        spikes.sort(key=lambda s: s.timestamp)
        return DataSourceBatch(spikes=spikes)


class TejidoGusano(_Base):
    """El conectoma hace de cultivo: los estímulos entran a las neuronas de tacto."""

    def __init__(self, semilla=0, barajar=None, ablacion=(), espejo=False):
        super().__init__(semilla)
        c = Conectoma(barajar, ablacion)
        self.cerebro = Cerebro(c, semilla=semilla)
        self.entrada = np.zeros(len(c.nombres))
        self.sensor = {canal: c.indice[n] for grupo in P.SENSORIAL.values() for canal, n in grupo.items()}
        atras, adelante = P.lectura(espejo)
        self.salida = {canal: c.ids(MANDO_ATRAS) for canal in atras}
        self.salida.update({canal: c.ids(MANDO_ADELANTE) for canal in adelante})
        for _ in range(1000):
            self.cerebro.paso(0.001)
        self.basal = {canal: float(self.cerebro.r[g].mean()) for canal, g in self.salida.items()}

    def tasas(self, estimulos, dt):
        for _, canal, amplitud in estimulos:
            if canal in self.sensor:
                self.entrada[self.sensor[canal]] += 1.5 * amplitud
        self.cerebro.paso(dt, self.entrada)
        self.entrada *= np.exp(-dt / 0.02)
        r = self.cerebro.r
        return [(canal, max(0.0, HZ_REPOSO + GANANCIA_HZ * (float(r[g].mean()) - self.basal[canal])))
                for canal, g in self.salida.items()]


class TejidoRelevo(_Base):
    """Cultivo de juguete para probar el modo híbrido en local (no es biología)."""

    def __init__(self, semilla=0, espejo=False):
        super().__init__(semilla)
        self.atras, self.adelante = P.lectura(espejo)
        self.a = self.b = 0.0

    def tasas(self, estimulos, dt):
        for _, canal, amp in estimulos:
            if canal in P.SENSORIAL["anterior"]:      # entrada "atrás"
                self.a += amp / 4
            elif canal in P.SENSORIAL["posterior"]:   # entrada "adelante"
                self.b += amp / 4
        self.a *= np.exp(-dt / 0.05)
        self.b *= np.exp(-dt / 0.05)
        ra = 5 + 60 * min(self.a + 0.2 * self.b, 2)
        rb = 5 + 60 * min(self.b + 0.2 * self.a, 2)
        return [(c, ra) for c in self.atras] + [(c, rb) for c in self.adelante]


def crear_gusano(**kw):
    return TejidoGusano(**kw)


def crear_relevo(**kw):
    return TejidoRelevo(**kw)
