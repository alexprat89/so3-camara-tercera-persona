# Star Ocean: Till the End of Time · Cámara detrás del personaje (estilo FFXII)

Parche `.pnach` para **PCSX2** que pone la cámara a la espalda de Fayt **al explorar y también en los combates**,
como en Final Fantasy XII. El stick derecho la gira y la sube o baja, R3 la vuelve a poner detrás y, si andas sin
tocarla, se coloca sola a tu espalda. En combate, además, el stick izquierdo se mueve según la cámara:
«arriba» lleva a Fayt hacia donde miras. Las escenas usan la cámara original del juego.

**Lo hizo Claude (Anthropic) y se regala gratis.** Claude buscó en el código del juego dónde se calculan la cámara
y el mando, escribió el parche en ensamblador MIPS de PS2 y lo probó en el emulador. La idea y la prueba final
jugando son de la persona que lo pidió, dueña de este repositorio.

![Explorando Grantier con la cámara detrás de Fayt](capturas/exploracion.png)
![Combate con la cámara detrás de Fayt](capturas/combate.png)

## Qué versión del juego

| | |
|---|---|
| Juego | Star Ocean: Till the End of Time (NTSC-U, 2 discos) |
| Serial | SLUS-20488 (disco 1) · SLUS-20891 (disco 2) |
| CRC (PCSX2) | 23A97857 (el mismo en los dos discos) |
| Emulador probado | PCSX2 v2.8.2 (macOS) |

Se probó con la traducción al español hecha por fans sobre la versión NTSC-U «undub». Funciona si PCSX2 muestra
exactamente ese serial y ese CRC (lo ves en la lista de juegos o en el registro al arrancar). Con la versión PAL
europea, la japonesa o la Director's Cut **no funciona**: las direcciones cambian.

Este repositorio **no incluye** el juego, ni la traducción, ni partidas: solo el parche y su documentación.

## Instalación (PCSX2 en Mac)

1. Descarga los dos archivos `.pnach` de este repositorio (botón verde **Code → Download ZIP**, o ábrelos uno a uno
   y pulsa *Download raw file*).
2. En el Finder, menú **Ir → Ir a la carpeta…** y escribe:
   `~/Library/Application Support/PCSX2/cheats/`
   Copia ahí `SLUS-20488_23A97857.pnach` y `SLUS-20891_23A97857.pnach` (uno para cada disco).
   - Windows: `Documentos\PCSX2\cheats\` · Linux: `~/.config/PCSX2/cheats/`
3. En PCSX2: clic derecho en el juego → **Propiedades** → **Trucos**. Marca **Activar trucos** y
   **Camara estilo FFXII**.
4. Arranca el juego. Para quitarlo, desmárcalo en el mismo sitio.

No modifica el disco ni tus partidas: solo cambia la memoria mientras el juego corre.

## Controles

| | Al explorar | En combate |
|---|---|---|
| Stick derecho, izquierda/derecha | Gira la cámara alrededor del personaje* | Igual |
| Stick derecho, arriba/abajo | Sube o baja la cámara (con límites) | Igual |
| R3 (pulsar el stick derecho) | Vuelve a poner la cámara detrás | Igual |
| Andar sin tocar la cámara | Se va colocando sola a tu espalda | Igual |
| Stick izquierdo | «Arriba» avanza hacia donde mira la cámara | El parche lo gira para que también sea así |

\* Viene con el giro invertido (stick a la derecha = la cámara gira hacia la izquierda), que es como lo quiso quien
lo pidió. Para el giro «normal» genera el parche con `SO3_GIRO_SIGNO=1` (ver abajo).

## Limitaciones conocidas

- La cámara no comprueba paredes ni objetos: en sitios estrechos puede quedar detrás de una columna o una planta.
- En combate la cámara está pensada para Fayt; si controlas a otro personaje no se ha probado.
- Probado en Grantier y en combates del simulador de batalla. Si encuentras un sitio donde falle, abre una *issue*
  con el lugar y qué pasa.

## Ajustarlo a tu gusto

El parche se genera con Python 3 (sin dependencias):

```bash
cd herramientas
SO3_GIRO_SIGNO=1 SO3_RADIO=800 python3 camara_pnach.py > ../SLUS-20488_23A97857.pnach
cp ../SLUS-20488_23A97857.pnach ../SLUS-20891_23A97857.pnach
```

| Variable | Por defecto | Qué cambia |
|---|---|---|
| `SO3_RADIO` | 720 | Distancia de la cámara al explorar |
| `SO3_ANG` | 24 | Inclinación inicial al explorar (grados) |
| `SO3_GIRO` | 2.6 | Velocidad de giro con el stick derecho |
| `SO3_GIRO_SIGNO` | -1 | Pon `1` para el giro «normal» |
| `SO3_INERCIA` | 0.25 | Suavidad con la que el giro arranca y frena (0..1) |
| `SO3_AUTO` | 0.03 | Rapidez con la que se pone sola a tu espalda al explorar (0 = nunca) |
| `SO3_C_RADIO` | 700 | Distancia de la cámara en combate |
| `SO3_C_ANG` | 24 | Inclinación inicial en combate (grados) |
| `SO3_C_AUTO` | 0.02 | Rapidez con la que se pone sola detrás en combate (0 = nunca) |

Cómo funciona por dentro: [docs/COMO_FUNCIONA.md](docs/COMO_FUNCIONA.md).

---

### English (short)

PCSX2 `.pnach` cheat for **Star Ocean: Till the End of Time NTSC-U (SLUS-20488 / SLUS-20891, CRC 23A97857)** that
adds an FFXII-style over-the-shoulder camera both in the field and in battles. The right stick orbits and
raises/lowers the camera, R3 recentres it, and it swings behind you on its own. In battle the left stick is
rotated so "up" moves towards where the camera looks. Cutscenes keep the original camera. Copy both `.pnach`
files into PCSX2's `cheats` folder and enable "Camara estilo FFXII" in the game's Properties → Cheats.
Made by Claude (Anthropic) and given away for free. MIT licence.

Star Ocean es una marca de Square Enix. Este proyecto no está afiliado a Square Enix ni a tri-Ace y no contiene
ningún archivo del juego.
