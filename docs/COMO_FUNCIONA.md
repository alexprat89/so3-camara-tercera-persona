# Cómo funciona por dentro

Todo el código del parche vive en una zona libre de la RAM (`0x000FE000`, variables en `0x000FF800`) y se engancha
al juego cambiando tres palabras. Nada se escribe en el disco.

## 1. Cámara al explorar

- La cámara de los mapas es un objeto cuya tabla de métodos está en `0x00152410`. Su entrada 5
  (`0x00152424`, original `0x00225D80`) se llama una vez por fotograma con `a0` = la cámara.
- El parche cambia esa entrada por su propio código, que ajusta los campos de la cámara y luego salta a la función
  original para que el juego haga los cálculos:
  - `+0x160` / `+0x174` giro (radianes) · `+0x124` altura (negativa = arriba) · `+0x128` distancia
  - `+0x2F0` puntero al personaje (posición en `+0x20`, cuaternión en `+0x30` como `(0, qy, 0, qw)`).
- El mando se lee de la zona de libpad: `0x001B7D5C` botones (R3 = bit 2 del primer byte, 0 = pulsado),
  `0x001B7D5E` RX, `0x001B7D5F` RY. Zona muerta y respuesta progresiva (x·|x|), giro con inercia.
- La recolocación automática compara, con vectores (sin senos ni cosenos), hacia dónde mira el personaje y hacia
  dónde mira la cámara, y se acerca poco a poco cuando el personaje anda hacia delante y no tocas el stick derecho.

## 2. Cámara en combate

- En combate la entrada anterior no se llama. Lo que sí se llama cada fotograma es la entrada 5 de la tabla de la
  **cámara que se dibuja** (`0x00179094`, original `0x004E1C30`). El puntero global a esa cámara está en `0x001B7C10`.
  - `+0x20/+0x24/+0x28`: posición del ojo (y negativa = arriba).
  - `+0x30..+0x3C`: cuaternión de orientación, en la convención del motor (el conjugado del estándar; la cámara
    mira hacia su +z local). Para giro ψ y cabeceo θ: `q = (c·sp, -s·cp, -s·sp, c·cp)` con
    `(c, s) = (cos ψ/2, sin ψ/2)` y `(cp, sp) = (cos θ/2, sin θ/2)`.
- Fayt en combate: puntero en `0x0059AE08` (tabla de entidades), objeto de clase `0x00178EA0`, posición `+0x20`,
  cuaternión `+0x30` como `(0, qy, 0, qw)`. El parche comprueba alineación, rango y clase antes de usarlo; si no
  cuadra (pantalla de resultados, etc.) deja la cámara del juego.
- El giro se guarda como el par `(c, s)` del medio ángulo y se rota cada fotograma; así no hace falta llamar a
  funciones trigonométricas del juego.

## 3. Stick izquierdo relativo a la cámara en combate

- El combate lee el stick de `0x001B7F74..77` (RX, RY, LX, LY del puerto 0). Lo rellena la rutina del mando
  `0x0011E540` (con `s5 = 0x001B7D00`, datos de `scePadRead` en `sp+0xC0`), con `sb` en `630/631(s3)`.
- En `0x0011E700` (original `lbu v1,197(sp)`) el parche mete un `jal` a su código, que gira LX/LY por ψ:
  `lx' = x·cos ψ − y·sin ψ`, `ly' = x·sin ψ + y·cos ψ`, solo en el puerto 0 y solo mientras la cámara de combate
  está activa (una marca que pone el código de la cámara y que caduca en pocos fotogramas). Si no, hace exactamente
  lo que hacía el juego.

## Herramientas

- `herramientas/camara_pnach.py`: genera el `.pnach` (ensamblador MIPS escrito a mano con `asm_ee.py`).
- `herramientas/pine.py`: cliente mínimo de PINE para leer y escribir la RAM de PCSX2 en directo
  (`EnablePINE = true`).
- `herramientas/mips_ee.py`: desensamblador sencillo y lector de la RAM de un guardado rápido `.p2s`.
