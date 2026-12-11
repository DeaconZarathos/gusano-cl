# Gusano en bucle cerrado: conectoma de *C. elegans* + SDK de Cortical Labs

## English summary

A closed-loop **prototype** that plugs the *C. elegans* connectome (302 neurons,
Cook et al. 2019) into the Cortical Labs `cl-sdk` simulator as a custom data
source. A "touch" is delivered with `neurons.stim()`, the response is read as
spikes, and the worm moves forward or backward.

* `python ejecutar.py` runs it locally; `python ejecutar.py --entorno cl1` is
  meant for a CL1. **It has never been run on a CL1**: please review the
  stimulation parameters (`gusano/protocolo.py`) before using live tissue.
* In `directo` mode on a CL1 the culture receives the touches and the connectome
  is not used. In `hibrido` mode the connectome runs in software and stimulates
  the culture.
* Simulation reproduces the direction of the touch reflex only under stated
  assumptions, and is not yet significant against shuffled connectomes
  (p = 0.069). See "Límites" below.

Testers with CL1 access and design criticism are very welcome.

---

Se toca al gusano en la cabeza o en la cola, un "tejido" responde a través de 64
electrodos y se decodifica si avanza o retrocede.

## Instalación (Python 3.12 o superior)

    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt

## Ejecutar

    python ejecutar.py                   # simulador local, tiempo real (~2 min)
    python ejecutar.py --rapido          # simulador acelerado
    python ejecutar.py --modo hibrido
    python analisis.py                   # robustez frente a barajados (solo numpy)

Cada ejecución crea en `resultados/` un `.json` (datos), un `.html` (la demo, se
abre en el navegador) y la grabación HDF5 del SDK. La demo reproduce los datos
registrados; no es una vista en vivo.

## Quién hace qué en cada modo

| | Simulador local | CL1 |
|---|---|---|
| `directo` | el conectoma *es* el tejido | el cultivo vivo recibe los toques. **El conectoma no interviene**: es el control biológico |
| `hibrido` | el conectoma corre en el programa y estimula un cultivo de juguete | el conectoma corre en el programa y estimula el cultivo vivo |

El simulador de Cortical Labs no responde a la estimulación. Por eso este proyecto
le conecta una fuente de datos propia (`gusano/tejido.py`).

## Para quien lo pruebe en un CL1

**Nadie ha ejecutado este código en un CL1.** Revísenlo antes con el equipo del
laboratorio: estimula tejido vivo.

    python ejecutar.py --entorno cl1 --ensayos 20
    python ejecutar.py --entorno cl1 --ensayos 20 --espejo     # obligatorio como control
    python ejecutar.py --entorno cl1 --modo hibrido

* Estímulo: bifásico, 1,0 µA, 160 µs por fase (0,16 nC). Toque = 10 pulsos a 50 Hz.
  En modo híbrido, pulsos sueltos a un máximo de 20 Hz durante 0,5 s.
* Entradas: canales 8-11 (cabeza) y 48-51 (cola). Lecturas: ver `gusano/protocolo.py`.
* En un cultivo la dirección puede salir "bien" solo por cercanía entre electrodos.
  Un efecto propio del tejido debería analizarse con y sin `--espejo`.
* El modo híbrido en CL1 es exploratorio: los umbrales no se han calibrado con
  actividad real.

Envíen de vuelta el `.json` y el `.h5`.

## Diseño experimental

* Condiciones: toque anterior, toque posterior y sin toque, en orden aleatorio.
* Índice por ensayo: (spikes adelante − atrás) en 500 ms tras el toque, menos lo
  mismo en los 500 ms previos, en Hz por canal. Positivo = avanza.
* Prueba: permutación, posterior > anterior (una cola).
* Controles: sin toque, `--barajar N`, `--ablacion AVA AVD`, `--espejo`.

## Resultados obtenidos hasta ahora (simulación)

Modo directo, 20 ensayos por condición, semilla 1:

| Condición | Índice (Hz) | IC 95 % |
|---|---|---|
| Cabeza | −6,7 | −7,9 a −5,4 |
| Cola | +4,4 | 2,3 a 6,5 |
| Sin toque | +0,2 | −1,4 a 1,9 |

Estos p-valores miden la diferencia entre toques dentro de **un** modelo; no
prueban que el conectoma sea especial. Eso lo mide `analisis.py` (48 combinaciones
de parámetros, 100 conectomas barajados; ver `docs/analisis_robustez.txt`):

| Lectura | Real: ambos reflejos | Barajados (media) | p empírico |
|---|---|---|---|
| Interneuronas de mando | 100 % | 20 % | 0,069 |
| Neuronas motoras | 48 % | 21 % | 0,248 |
| Mando, tacto excitatorio | 0 % | 18 % | 1,0 |

## Límites: léanlos antes de citar nada
En `ejemplos/` hay otra corrida (Windows, simulador local) con su demo: cabeza
−8,3 Hz, cola +4,7 Hz, sin toque −0,4 Hz. Las cifras varían entre ejecuciones por
el ruido y los tiempos. Para ver la demo, descargue el `.html` y ábralo.
1. **No es significativo todavía** frente a barajados (p = 0,069).
2. **Depende de un supuesto**: que las sinapsis químicas de las neuronas de tacto
   inhiben. Si excitan, el reflejo no aparece.
3. **Decisiones tomadas después de ver datos**: la lectura pasó de neuronas motoras
   a interneuronas de mando y se cambiaron ganancias, reposo, ruido y la rejilla.
   Es un estudio exploratorio.
4. **Las ablaciones no reproducen la biología**: quitar AVA o AVD no elimina el
   retroceso en este modelo, pese a que en el animal las ablaciones de interneuronas
   de mando sí lo alteran (Chalfie et al. 1985).
5. En las corridas de ejemplo, el "retroceso" al tocar la cabeza se debe sobre todo
   a que se apaga la actividad de avance, no a que se active la de retroceso.
6. El modo híbrido en local acierta casi siempre **por construcción**: el cultivo
   de juguete repite lo que se le estimula. Solo prueba que la cadena funciona.
7. El electrodo virtual amplifica mucho (1500 Hz por unidad de actividad).
8. Modelo de actividad graduada, sin neuropéptidos ni cuerpo físico.

Un siguiente paso confirmatorio: fijar por escrito modelo y métrica, y probarlos
en datos no usados aquí (p. ej. los conectomas de Witvliet et al. 2021).

## Créditos

Conectoma: Cook et al. 2019 (ver `datos/FUENTE.txt`). `cl-sdk` es de Cortical Labs
y su licencia es CC BY-NC 4.0 (uso no comercial).
