"""Bucle cerrado: toca al gusano, escucha al tejido y mide hacia dónde se mueve.

Este módulo usa solo la API pública `cl`, igual en el simulador y en el CL1.
"""
import numpy as np
import cl
from cl import BurstDesign, ChannelSet, StimDesign

from . import protocolo as P
from .conectoma import Conectoma, MANDO_ADELANTE, MANDO_ATRAS, TACTO_ANTERIOR, TACTO_POSTERIOR
from .modelo import Cerebro, Parametros

CONDICIONES = ["anterior", "posterior", "sin_toque"]


class ConectomaEnSoftware:
    """Modo híbrido: el conectoma corre aquí y sus órdenes motoras estimulan al cultivo."""

    def __init__(self, semilla, barajar, ablacion):
        c = Conectoma(barajar, ablacion)
        self.cerebro = Cerebro(c, Parametros(ruido=0.0), semilla)   # codificador sin ruido
        self.atras, self.adelante = c.ids(MANDO_ATRAS), c.ids(MANDO_ADELANTE)
        self.tacto = {"anterior": c.ids(TACTO_ANTERIOR), "posterior": c.ids(TACTO_POSTERIOR)}
        for _ in range(500):
            self.cerebro.paso(0.002)
        self.base = self._ordenes()

    def _ordenes(self):
        r = self.cerebro.r
        return np.array([r[self.atras].mean(), r[self.adelante].mean()])

    def avanzar(self, toque):
        entrada = np.zeros(len(self.cerebro.v))
        if toque:
            entrada[self.tacto[toque]] = 1.5
        for _ in range(5):                      # 5 pasos de 2 ms = 1 tick
            self.cerebro.paso(0.002, entrada)
        return self._ordenes() - self.base


def ejecutar(neurons, *, ensayos=20, semilla=1, modo="directo", espejo=False,
             barajar=None, ablacion=(), avisar=print):
    rng = np.random.default_rng(semilla)
    orden = rng.permutation(CONDICIONES * ensayos).tolist()
    atras, adelante = P.lectura(espejo)
    diseno = StimDesign(P.FASE_us, -P.CORRIENTE_uA, P.FASE_us, P.CORRIENTE_uA)
    toque = BurstDesign(P.PULSOS, P.FRECUENCIA_Hz)
    hibrido = ConectomaEnSoftware(semilla, barajar, ablacion) if modo == "hibrido" else None

    hz = P.TICKS_POR_SEGUNDO
    n_pre, n_resp, n_des = (int(s * hz) for s in (P.PRE_s, P.RESPUESTA_s, P.DESCANSO_s))
    n_toque = int(P.PULSOS / P.FRECUENCIA_Hz * hz)
    largo = n_pre + n_resp + n_des
    fps = neurons.get_frames_per_second()
    ciego = fps * P.CIEGO_ms // 1000

    flujo = neurons.create_data_stream(name="gusano_ensayos", attributes={"modo": modo, "espejo": espejo})
    resultados, ultimo_pulso = [], -10**12

    for tick in neurons.loop(ticks_per_second=hz, stop_after_ticks=largo * len(orden) + 1,
                             jitter_tolerance_frames=250):
        i, paso = divmod(tick.iteration, largo)
        if i >= len(orden):
            break
        condicion = orden[i]
        if paso == 0:
            ensayo = {"condicion": condicion, "spikes": [], "t0": None}

        if paso == n_pre:
            ensayo["t0"] = tick.iteration_timestamp
            flujo.append(tick.iteration_timestamp, {"ensayo": i, "condicion": condicion})
            if condicion != "sin_toque" and not hibrido:
                neurons.stim(ChannelSet(*P.SENSORIAL[condicion]), diseno, toque)

        if hibrido:
            en_toque = n_pre <= paso < n_pre + n_toque and condicion != "sin_toque"
            orden_motora = hibrido.avanzar(condicion if en_toque else None)
            if n_pre <= paso < n_pre + n_resp and paso % 5 == 0:
                balance = orden_motora[1] - orden_motora[0]            # adelante - atrás
                if abs(balance) > 0.001:
                    zona = "posterior" if balance > 0 else "anterior"
                    neurons.stim(ChannelSet(*P.SENSORIAL[zona]), diseno)

        pulsos = [s.timestamp for s in tick.analysis.stims]
        for s in tick.analysis.spikes:
            previos = [p for p in pulsos if p <= s.timestamp] + [ultimo_pulso]
            if s.timestamp - max(previos) >= ciego:
                ensayo["spikes"].append((s.timestamp, s.channel))
        if pulsos:
            ultimo_pulso = max(pulsos)

        if paso == n_pre + n_resp + 1:
            resultados.append(_cerrar(ensayo, fps, atras, adelante))
            e = resultados[-1]
            avisar(f"ensayo {i + 1:3d}/{len(orden)}  {condicion:10s}  índice={e['indice']:+7.1f} Hz")

    return resultados


def _cerrar(ensayo, fps, atras, adelante):
    t0 = ensayo["t0"]
    ms = [(round((t - t0) * 1000 / fps, 1), ch) for t, ch in ensayo["spikes"]]

    def diferencia(desde, hasta):           # (adelante - atrás), Hz por canal
        dentro = [ch for t, ch in ms if desde <= t < hasta]
        s = (hasta - desde) / 1000
        return (sum(ch in adelante for ch in dentro) / len(adelante)
                - sum(ch in atras for ch in dentro) / len(atras)) / s

    indice = diferencia(0, P.RESPUESTA_s * 1000) - diferencia(-P.PRE_s * 1000, 0)
    return {"condicion": ensayo["condicion"], "indice": round(indice, 2),
            "spikes": [x for x in ms if -P.PRE_s * 1000 <= x[0] < P.RESPUESTA_s * 1000]}


def resumir(resultados, semilla=0, n_perm=10_000):
    rng = np.random.default_rng(semilla)
    datos = {c: np.array([e["indice"] for e in resultados if e["condicion"] == c]) for c in CONDICIONES}
    resumen = {}
    for c, x in datos.items():
        medias = rng.choice(x, (2000, len(x))).mean(1)
        resumen[c] = {"n": len(x), "media": float(x.mean()),
                      "ic95": [float(q) for q in np.percentile(medias, [2.5, 97.5])]}
    a, p = datos["anterior"], datos["posterior"]
    observada = p.mean() - a.mean()
    juntos = np.concatenate([a, p])
    extremos = 0
    for _ in range(n_perm):
        rng.shuffle(juntos)
        extremos += juntos[len(a):].mean() - juntos[:len(a)].mean() >= observada
    resumen["posterior_menos_anterior"] = float(observada)
    resumen["p_permutacion"] = (extremos + 1) / (n_perm + 1)
    resumen["aciertos"] = float(((a < 0).sum() + (p > 0).sum()) / (len(a) + len(p)))
    return resumen
