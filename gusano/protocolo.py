"""Mapa de electrodos y parámetros de estimulación, comunes al simulador y al CL1.

El CL1 tiene 64 canales; 0, 4, 7, 56 y 63 no se pueden estimular.
"""
SENSORIAL = {                      # canal -> neurona de tacto que representa
    "anterior":  {8: "ALML", 9: "ALMR", 10: "AVM", 11: "ALML"},
    "posterior": {48: "PLML", 49: "PLMR", 50: "PLML", 51: "PLMR"},
}
LECTURA_ATRAS    = [17, 18, 19, 20, 25, 26, 27, 28]    # mando atrás (AVA, AVD, AVE)
LECTURA_ADELANTE = [33, 34, 35, 36, 41, 42, 43, 44]    # mando adelante (AVB, PVC)


def lectura(espejo=False):
    """Con espejo=True se intercambian las zonas de lectura (control espacial en CL1)."""
    return (LECTURA_ADELANTE, LECTURA_ATRAS) if espejo else (LECTURA_ATRAS, LECTURA_ADELANTE)


# Estímulo bifásico de carga balanceada, fase negativa primero.
CORRIENTE_uA = 1.0
FASE_us = 160
PULSOS = 10
FRECUENCIA_Hz = 50                 # 10 pulsos a 50 Hz = un "toque" de 200 ms

PRE_s, RESPUESTA_s, DESCANSO_s = 0.5, 0.5, 1.0
CIEGO_ms = 3                       # se ignoran spikes justo tras un pulso (artefacto)
TICKS_POR_SEGUNDO = 100
