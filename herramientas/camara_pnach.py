#!/usr/bin/env python3
"""Genera el parche de cámara estilo FFXII para Star Ocean: Till the End of Time
(traducción española v1.0 sobre la undub NTSC-U; SLUS-20488 / SLUS-20891, CRC 23A97857).

Autor: Claude · 2026-12-12 · PCSX2 v2.8.2. Mismo comportamiento que el prototipo por PINE
que se aprobó jugando, pero dentro del juego, sin depender de PINE.

Cómo funciona (detalle en docs/COMO_FUNCIONA.md):
- La cámara de exploración es un objeto (en Grantier, 0x0055F430) cuya vtabla está en 0x00152410.
  La entrada 5 (0x00152424 -> 0x00225D80) se llama una vez por fotograma con a0 = la cámara
 . El parche cambia esa entrada por CUEVA.
- CUEVA ajusta los campos de la cámara y salta a la función original (0x00225D80), que hace los cálculos:
    +0x160 y +0x174 giro (rad) · +0x124 altura (negativa = arriba) · +0x128 distancia
    +0x040 posición calculada de la cámara · +0x260 punto al que mira · +0x2F0 puntero al personaje
  Personaje: posición +0x20 (x, y, z), cuaternión +0x30 (0, qy, 0, qw).
- Mando (zona fija): 0x001B7D5C botones (0 = pulsado; R3 = bit 2 del primer byte), 0x001B7D5E RX, 0x001B7D5F RY.
- Sin senos ni cosenos: el error de giro se saca con vectores (dirección cámara→personaje frente a hacia dónde
  mira el personaje), así que no hace falta llamar a funciones del juego.
- Código en 0x000FE000 y variables en 0x000FF800 (zona vacía por debajo del ejecutable).

Uso: python3 camara_pnach.py > ../SLUS-20488_23A97857.pnach
Ajustes por variables de entorno SO3_* (ver abajo).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asm_ee import *  # noqa: E402,F403

VTABLA_ENTRADA = 0x00152424
F_ORIG = 0x00225D80
CUEVA = 0x000FE000
VARS = 0x000FF800
MANDO_HI = 0x001B            # 0x001B7D5C = (0x001B << 16) + 0x7D5C
M_BOT, M_RX, M_RY = 0x7D5C, 0x7D5E, 0x7D5F

E = os.environ.get
RADIO = float(E("SO3_RADIO", 720.0))          # distancia total al personaje (serie ≈ 1025)
ANG0 = math.radians(float(E("SO3_ANG", 24.0)))  # inclinación inicial
H0 = -RADIO * math.sin(ANG0)
H_MIN = -RADIO * math.sin(math.radians(60))    # lo más alta
H_MAX = -RADIO * math.sin(math.radians(5))     # lo más baja
GIRO = math.radians(float(E("SO3_GIRO", 2.6)))  # rad/fotograma con el stick a tope
GIRO_SIGNO = float(E("SO3_GIRO_SIGNO", -1))     # -1: stick a la derecha gira la cámara hacia la izquierda (gusto de Alex); 1: al revés
ALT_VEL = RADIO * 0.018                         # unidades de altura por fotograma con el stick a tope
INERCIA = float(E("SO3_INERCIA", 0.25))
AUTO = float(E("SO3_AUTO", 0.03))               # rapidez de recolocación sola
REC = 0.2                                       # rapidez al pulsar R3
CONO = math.cos(math.radians(70))               # solo se recoloca sola si el personaje anda hacia delante
ESPERA = 45                                     # fotogramas sin tocar el stick derecho antes de recolocarse
ZM = 24.0

# variables (desplazamientos sobre VARS)
V_INI, V_H, V_VG, V_VS, V_Q, V_PX, V_PZ, V_REC = 0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x18, 0x1C


def fconst(p, freg, x, tmp="at"):
    b = fbits(x)
    p(lui(tmp, b >> 16), ori(tmp, tmp, b & 0xFFFF), mtc1(tmp, freg))


def slti(rt, rs, imm): return (0x0A << 26) | (REG[rs] << 21) | (REG[rt] << 16) | (imm & 0xFFFF)


def eje(p, treg, fdst, etq):
    """fdst = valor del stick (byte en treg) en [-1, 1] con zona muerta y respuesta progresiva (x·|x|)."""
    p(mtc1(treg, 1), cvt_s_w(1, 1))                  # f1 = byte
    fconst(p, 2, 128.0); p(sub_s(1, 1, 2))           # f1 = v - 128
    p(abs_s(3, 1))                                   # f3 = |v|
    fconst(p, 2, ZM); p(sub_s(3, 3, 2))              # f3 = |v| - ZM
    p(mtc1("zero", 4), max_s(3, 3, 4))               # max(.., 0)
    fconst(p, 2, 1.0 / (127.0 - ZM)); p(mul_s(3, 3, 2))
    fconst(p, 2, 1.0); p(min_s(3, 3, 2))             # 0..1
    p(mul_s(3, 3, 3))                                # progresiva
    p(c_lt_s(1, 4))                                  # v < 0 ?
    p.br(bc1f, to=etq); p(NOP)
    p(neg_s(3, 3))
    p.label(etq)
    p(mov_s(fdst, 3))


# ---------------- combate (v2, 2026-12-12) ----------------
MARCA = 0x4B189680            # 1e7 en +0x124 de la cámara de exploración durante el combate
TABLA_FAYT = 0x0059AE08       # puntero al personaje controlado en combate (clase 0x178EA0)
CLASE_PJ = 0x00178EA0
VT_CAM5 = 0x00179094          # vtabla de la cámara que se dibuja, entrada 5 (se llama cada fotograma)
F_CAM5 = 0x004E1C30
PCAM = 0x001B7C10             # puntero a la cámara que se dibuja (clase 0x179080)
CLASE_CAM = 0x00179080
BUF = (0x7D60, 0x7DE0, 0x7F76)   # LX/LY: dos búferes de libpad y la copia del juego        # LX/LY en los dos búferes del mando (0x001B....)
B_INI, B_C, B_S, B_SP, B_VG, B_VS, B_Q, B_PX, B_PZ, B_REC, B_L0, B_L1, B_L2, B_VIVO = (0x20 + 4 * i for i in range(14))
# Rutina del juego que copia el mando a 0x001B7F74..77 (RX, RY, LX, LY del puerto 0): 0x0011E540 (s5 = 0x001B7D00,
# s3 = s5 + 4·puerto, datos de scePadRead en sp+0xC0). En 0x0011E700 (lbu v1,197(sp); luego sb v1,631(s3)) metemos
# un jal a mando(): el stick izquierdo sale ya girado por ψ cuando la cámara de combate está viva.
SITIO_MANDO = 0x0011E700
ORIG_MANDO = 0x93A300C5
B_R = float(E("SO3_C_RADIO", 700.0))            # distancia de la cámara al pecho de Fayt
B_PECHO = 110.0
B_ANG0 = math.radians(float(E("SO3_C_ANG", 24.0)))
B_SPMIN, B_SPMAX = math.sin(math.radians(5) / 2), math.sin(math.radians(55) / 2)
B_PVEL = math.radians(1.2) / 2
B_AUTO = float(E("SO3_C_AUTO", 0.02))


def srl(rd, rt, sa): return (REG[rt] << 16) | (REG[rd] << 11) | (sa << 6) | 0x02
def sll(rd, rt, sa): return (REG[rt] << 16) | (REG[rd] << 11) | (sa << 6)
def or_(rd, rs, rt): return (REG[rs] << 21) | (REG[rt] << 16) | (REG[rd] << 11) | 0x25


def combate(p):
    """Cámara detrás de Fayt en combate + stick izquierdo girado para que «arriba» sea «hacia delante»."""
    p.label("combate")
    hi, lo = hi_lo(VARS)
    p(lui("t9", hi), addiu("t9", "t9", lo))
    p(lw("t1", 0x74, "t9"), addiu("t1", "t1", 1), sw("t1", 0x74, "t9"))   # contador (diagnóstico)
    hi, lo = hi_lo(TABLA_FAYT)
    p(lui("t2", hi), lw("t0", lo, "t2"))                               # t0 = Fayt (combate)
    p.br(beq, "t0", "zero", to="fin_c"); p(NOP)
    p(andi("t3", "t0", 0xF))                                           # puntero alineado
    p.br(bne, "t3", "zero", to="fin_c"); p(NOP)
    p(srl("t3", "t0", 25))                                             # y dentro de los 32 MiB
    p.br(bne, "t3", "zero", to="fin_c"); p(NOP)
    p(lw("t3", 0, "t0"), lui("t4", CLASE_PJ >> 16), ori("t4", "t4", CLASE_PJ & 0xFFFF))
    p.br(bne, "t3", "t4", to="fin_c"); p(NOP)
    p(lui("t2", PCAM >> 16), lw("t1", PCAM & 0xFFFF, "t2"))          # t1 = cámara que se dibuja
    p.br(bne, "t1", "a0", to="fin_c"); p(NOP)                          # la cámara solo con esa
    p(lw("t1", 0x70, "t9"), addiu("t1", "t1", 1), sw("t1", 0x70, "t9"))   # contador combate activo
    p(addu("t1", "a0", "zero"))

    # inicio: detrás de Fayt
    p(lw("t3", B_INI, "t9"))
    p.br(bne, "t3", "zero", to="b_ini_ok"); p(NOP)
    p(lwc1(0, 0x3C, "t0"), swc1(0, B_C, "t9"), lwc1(0, 0x34, "t0"), swc1(0, B_S, "t9"))
    fconst(p, 0, math.sin(B_ANG0 / 2)); p(swc1(0, B_SP, "t9"))
    p(sw("zero", B_VG, "t9"), sw("zero", B_VS, "t9"), sw("zero", B_Q, "t9"), sw("zero", B_REC, "t9"))
    p(addiu("t3", "zero", -1), sw("t3", B_L0, "t9"), sw("t3", B_L1, "t9"), sw("t3", B_L2, "t9"))
    p(lwc1(0, 0x20, "t0"), swc1(0, B_PX, "t9"), lwc1(0, 0x28, "t0"), swc1(0, B_PZ, "t9"))
    p(addiu("t3", "zero", 1), sw("t3", B_INI, "t9"))
    p.label("b_ini_ok")
    p(addiu("t3", "zero", 3), sw("t3", B_VIVO, "t9"))              # «cámara de combate viva» (la gasta mando())

    # stick derecho
    p(lui("t2", MANDO_HI))
    p(lbu("t3", M_RX, "t2"), lbu("t4", M_RY, "t2"), lbu("t5", M_BOT, "t2"))
    eje(p, "t3", 10, "b_rx")
    eje(p, "t4", 11, "b_ry")
    p(mtc1("zero", 4))
    p(lw("t6", B_Q, "t9"), addiu("t6", "t6", 1))
    p(abs_s(5, 10), abs_s(6, 11), add_s(5, 5, 6), c_lt_s(4, 5))
    p.br(bc1f, to="b_q1"); p(NOP)
    p(addiu("t6", "zero", 0))
    p.label("b_q1")
    p(slti("t7", "t6", 1000))
    p.br(bne, "t7", "zero", to="b_q2"); p(NOP)
    p(addiu("t6", "zero", 1000))
    p.label("b_q2")
    p(sw("t6", B_Q, "t9"))
    fconst(p, 7, INERCIA)
    fconst(p, 2, GIRO_SIGNO * GIRO); p(mul_s(5, 10, 2))
    p(lwc1(8, B_VG, "t9"), sub_s(5, 5, 8), mul_s(5, 5, 7), add_s(8, 8, 5), swc1(8, B_VG, "t9"))     # f8 = vgiro
    fconst(p, 2, -B_PVEL); p(mul_s(5, 11, 2))
    p(lwc1(9, B_VS, "t9"), sub_s(5, 5, 9), mul_s(5, 5, 7), add_s(9, 9, 5), swc1(9, B_VS, "t9"))     # f9 = vincl
    p(andi("t7", "t5", 0x04))
    p.br(bne, "t7", "zero", to="b_r3"); p(NOP)
    p(addiu("t7", "zero", 1), sw("t7", B_REC, "t9"))
    p.label("b_r3")

    # giro: (c, s) *= (1, dψ/2)
    p(lwc1(12, B_C, "t9"), lwc1(13, B_S, "t9"))
    fconst(p, 2, 0.5); p(mul_s(14, 8, 2))                              # f14 = dψ/2
    p(mul_s(15, 13, 14), sub_s(15, 12, 15))                            # c' = c - s·d
    p(mul_s(16, 12, 14), add_s(16, 13, 16))                            # s' = s + c·d
    p(mov_s(12, 15), mov_s(13, 16))
    # hacia dónde mira Fayt: (qw, qy); elige el signo más cercano
    p(lwc1(17, 0x3C, "t0"), lwc1(18, 0x34, "t0"))
    p(mul_s(1, 12, 17), mul_s(2, 13, 18), add_s(1, 1, 2))              # f1 = dot
    p(mtc1("zero", 4), c_lt_s(1, 4))
    p.br(bc1f, to="b_sg"); p(NOP)
    p(neg_s(17, 17), neg_s(18, 18), neg_s(1, 1))
    p.label("b_sg")
    # factor de acercamiento f3: R3 -> 0.2 ; auto -> B_AUTO si procede ; si no 0
    p(mtc1("zero", 3))
    p(lw("t7", B_REC, "t9"))
    p.br(beq, "t7", "zero", to="b_auto"); p(NOP)
    fconst(p, 3, 0.2)
    fconst(p, 2, 0.9999); p(c_lt_s(2, 1))
    p.br(bc1f, to="b_mezcla"); p(NOP)
    p(sw("zero", B_REC, "t9"))
    p.br(beq, "zero", "zero", to="b_mezcla"); p(NOP)
    p.label("b_auto")
    p(slti("t7", "t6", ESPERA))
    p.br(bne, "t7", "zero", to="b_mezcla"); p(NOP)
    # ¿se mueve? y ¿anda hacia delante? (cos(ψ-h) = 2·dot² - 1 > CONO)
    p(lwc1(5, 0x20, "t0"), lwc1(6, B_PX, "t9"), sub_s(6, 5, 6))
    p(lwc1(5, 0x28, "t0"), lwc1(2, B_PZ, "t9"), sub_s(2, 5, 2))
    p(mul_s(6, 6, 6), mul_s(2, 2, 2), add_s(6, 6, 2))
    fconst(p, 2, 0.25); p(c_lt_s(2, 6))
    p.br(bc1f, to="b_mezcla"); p(NOP)
    p(mul_s(5, 1, 1), add_s(5, 5, 5))
    fconst(p, 2, 1.0 + CONO); p(c_lt_s(2, 5))
    p.br(bc1f, to="b_mezcla"); p(NOP)
    fconst(p, 3, B_AUTO)
    p.label("b_mezcla")
    p(sub_s(5, 17, 12), mul_s(5, 5, 3), add_s(12, 12, 5))
    p(sub_s(5, 18, 13), mul_s(5, 5, 3), add_s(13, 13, 5))
    # normaliza (c, s)
    p(mul_s(5, 12, 12), mul_s(6, 13, 13), add_s(5, 5, 6), sqrt_s(5, 5))
    fconst(p, 2, 0.001); p(max_s(5, 5, 2))
    p(div_s(12, 12, 5), div_s(13, 13, 5))
    p(swc1(12, B_C, "t9"), swc1(13, B_S, "t9"))
    p(lwc1(5, 0x20, "t0"), swc1(5, B_PX, "t9"), lwc1(5, 0x28, "t0"), swc1(5, B_PZ, "t9"))
    # inclinación: sp += vincl (límites), cp = sqrt(1 - sp²)
    p(lwc1(14, B_SP, "t9"), add_s(14, 14, 9))
    fconst(p, 2, B_SPMIN); p(max_s(14, 14, 2))
    fconst(p, 2, B_SPMAX); p(min_s(14, 14, 2))
    p(swc1(14, B_SP, "t9"))
    fconst(p, 2, 1.0); p(mul_s(15, 14, 14), sub_s(15, 2, 15), sqrt_s(15, 15))      # f15 = cp
    # senos/cosenos: sψ = 2cs, cψ = c² - s², sθ = 2·sp·cp, cθ = cp² - sp²
    p(mul_s(16, 12, 13), add_s(16, 16, 16))                            # f16 = sψ
    p(mul_s(17, 12, 12), mul_s(5, 13, 13), sub_s(17, 17, 5))           # f17 = cψ
    p(mul_s(18, 14, 15), add_s(18, 18, 18))                            # f18 = sθ
    p(mul_s(19, 15, 15), mul_s(5, 14, 14), sub_s(19, 19, 5))           # f19 = cθ
    # ojo = pecho - R·(sψ·cθ, sθ, cψ·cθ)
    fconst(p, 2, B_R)
    p(mul_s(5, 16, 19), mul_s(5, 5, 2), lwc1(6, 0x20, "t0"), sub_s(6, 6, 5), swc1(6, 0x20, "t1"))
    p(mul_s(5, 18, 2), lwc1(6, 0x24, "t0"))
    fconst(p, 7, -B_PECHO); p(add_s(6, 6, 7), sub_s(6, 6, 5), swc1(6, 0x24, "t1"))
    p(mul_s(5, 17, 19), mul_s(5, 5, 2), lwc1(6, 0x28, "t0"), sub_s(6, 6, 5), swc1(6, 0x28, "t1"))
    # cuaternión del motor (conjugado): (c·sp, -s·cp, -s·sp, c·cp)
    p(mul_s(5, 12, 14), swc1(5, 0x30, "t1"))
    p(mul_s(5, 13, 15), neg_s(5, 5), swc1(5, 0x34, "t1"))
    p(mul_s(5, 13, 14), neg_s(5, 5), swc1(5, 0x38, "t1"))
    p(mul_s(5, 12, 15), swc1(5, 0x3C, "t1"))

    p.label("fin_c")
    p(j(F_CAM5), NOP)


def mando(p):
    """Llamada desde la rutina del mando del juego (0x0011E700). Ranura de retardo: sb v1,631(s3) (LY sin girar)."""
    p.label("mando")
    p.br(bne, "s3", "s5", to="fin_m"); p(NOP)                        # solo el puerto 0
    hi, lo = hi_lo(VARS)
    p(lui("t9", hi), addiu("t9", "t9", lo))
    p(lw("t3", B_VIVO, "t9"))
    p.br(blez, "t3", to="fin_m"); p(NOP)
    p(addiu("t3", "t3", -1), sw("t3", B_VIVO, "t9"))
    p(lw("t3", B_INI, "t9"))
    p.br(beq, "t3", "zero", to="fin_m"); p(NOP)
    # sψ = 2cs, cψ = c² - s²
    p(lwc1(12, B_C, "t9"), lwc1(13, B_S, "t9"))
    p(mul_s(16, 12, 13), add_s(16, 16, 16))
    p(mul_s(17, 12, 12), mul_s(5, 13, 13), sub_s(17, 17, 5))
    p(lbu("t3", 0xC4, "sp"), lbu("t4", 0xC5, "sp"))                   # LX, LY de scePadRead
    p(addiu("t3", "t3", -128), addiu("t4", "t4", -128))
    p(mtc1("t3", 1), cvt_s_w(1, 1), mtc1("t4", 2), cvt_s_w(2, 2))
    p(mul_s(5, 1, 17), mul_s(6, 2, 16), sub_s(5, 5, 6))                # lx' = x·cψ - y·sψ
    p(mul_s(6, 1, 16), mul_s(7, 2, 17), add_s(6, 6, 7))                # ly' = x·sψ + y·cψ
    for fr, reg in ((5, "t3"), (6, "t4")):
        fconst(p, 7, -128.0); p(max_s(fr, fr, 7))
        fconst(p, 7, 127.0); p(min_s(fr, fr, 7))
        p(cvt_w_s(fr, fr), mfc1(reg, fr), addiu(reg, reg, 128))
    p(sb("t3", 0x276, "s3"), sb("t4", 0x277, "s3"))
    p(jr("ra"), NOP)
    p.label("fin_m")
    p(lbu("t3", 0xC5, "sp"), sb("t3", 0x277, "s3"))                   # lo que hacía el juego
    p(jr("ra"), NOP)


def construir():
    p = Prog(CUEVA)
    hi, lo = hi_lo(VARS)
    p(lui("t9", hi), addiu("t9", "t9", lo))          # t9 = VARS
    p(sw("zero", B_INI, "t9"))                       # fuera de combate: reinicia el estado del combate
    p(lw("t0", 0x2F0, "a0"))                         # t0 = personaje
    p.br(beq, "t0", "zero", to="fin"); p(NOP)

    # --- inicialización (una vez) ---
    p(lw("t1", V_INI, "t9"))
    p.br(bne, "t1", "zero", to="ini_ok"); p(NOP)
    fconst(p, 0, H0); p(swc1(0, V_H, "t9"))
    p(sw("zero", V_VG, "t9"), sw("zero", V_VS, "t9"), sw("zero", V_Q, "t9"), sw("zero", V_REC, "t9"))
    p(lwc1(0, 0x20, "t0"), swc1(0, V_PX, "t9"), lwc1(0, 0x28, "t0"), swc1(0, V_PZ, "t9"))
    p(addiu("t1", "zero", 1), sw("t1", V_INI, "t9"))
    p.label("ini_ok")

    # --- mando ---
    p(lui("t2", MANDO_HI))
    p(lbu("t3", M_RX, "t2"), lbu("t4", M_RY, "t2"), lbu("t5", M_BOT, "t2"))
    eje(p, "t3", 10, "rx_pos")                       # f10 = rx
    eje(p, "t4", 11, "ry_pos")                       # f11 = ry
    # quieto: 0 si se toca el stick, si no +1 (tope 1000)
    p(mtc1("zero", 4))
    p(lw("t6", V_Q, "t9"), addiu("t6", "t6", 1))
    p(abs_s(5, 10), abs_s(6, 11), add_s(5, 5, 6))
    p(c_lt_s(4, 5))
    p.br(bc1f, to="q_sig"); p(NOP)
    p(addiu("t6", "zero", 0))
    p.label("q_sig")
    p(slti("t7", "t6", 1000))
    p.br(bne, "t7", "zero", to="q_ok"); p(NOP)
    p(addiu("t6", "zero", 1000))
    p.label("q_ok")
    p(sw("t6", V_Q, "t9"))
    # velocidad de giro con inercia: vg += (rx·GIRO - vg)·INERCIA
    fconst(p, 7, INERCIA)
    fconst(p, 2, GIRO_SIGNO * GIRO); p(mul_s(5, 10, 2))
    p(lwc1(8, V_VG, "t9"), sub_s(5, 5, 8), mul_s(5, 5, 7), add_s(8, 8, 5), swc1(8, V_VG, "t9"))   # f8 = vg
    # velocidad vertical: vs += (ry·ALT_VEL - vs)·INERCIA  (stick arriba, ry<0 => altura más negativa = sube)
    fconst(p, 2, ALT_VEL); p(mul_s(5, 11, 2))
    p(lwc1(9, V_VS, "t9"), sub_s(5, 5, 9), mul_s(5, 5, 7), add_s(9, 9, 5), swc1(9, V_VS, "t9"))   # f9 = vs
    # R3 => recentrar
    p(andi("t7", "t5", 0x04))
    p.br(bne, "t7", "zero", to="r3_no"); p(NOP)
    p(addiu("t7", "zero", 1), sw("t7", V_REC, "t9"))
    p.label("r3_no")

    # --- geometría: seno/coseno del error de giro ---
    # d = cámara - punto de mira (horizontal); sψ = -dx/L, cψ = dz/L
    p(lwc1(1, 0x40, "a0"), lwc1(2, 0x260, "a0"), sub_s(1, 1, 2))      # dx
    p(lwc1(3, 0x48, "a0"), lwc1(2, 0x268, "a0"), sub_s(3, 3, 2))      # dz
    p(mul_s(4, 1, 1), mul_s(5, 3, 3), add_s(4, 4, 5), sqrt_s(4, 4))   # L
    fconst(p, 5, 1.0); p(max_s(4, 4, 5))                              # evita dividir por 0
    p(div_s(1, 1, 4), neg_s(1, 1))                                    # f1 = sψ
    p(div_s(3, 3, 4))                                                 # f3 = cψ
    # personaje: sθ = 2·qy·qw, cθ = qw² - qy²
    p(lwc1(5, 0x34, "t0"), lwc1(6, 0x3C, "t0"))
    p(mul_s(12, 5, 6), add_s(12, 12, 12))                             # f12 = sθ
    p(mul_s(13, 6, 6), mul_s(14, 5, 5), sub_s(13, 13, 14))            # f13 = cθ
    # se = cθ·sψ - sθ·cψ ; ce = -(cθ·cψ + sθ·sψ)
    p(mul_s(14, 13, 1), mul_s(15, 12, 3), sub_s(14, 14, 15))          # f14 = se
    p(mul_s(15, 13, 3), mul_s(16, 12, 1), add_s(15, 15, 16), neg_s(15, 15))   # f15 = ce
    # ¿se ha movido? (distancia² > 0.25) y guarda la posición
    p(lwc1(1, 0x20, "t0"), lwc1(2, V_PX, "t9"), sub_s(2, 1, 2), swc1(1, V_PX, "t9"))
    p(lwc1(3, 0x28, "t0"), lwc1(4, V_PZ, "t9"), sub_s(4, 3, 4), swc1(3, V_PZ, "t9"))
    p(mul_s(2, 2, 2), mul_s(4, 4, 4), add_s(17, 2, 4))                # f17 = mov²

    # --- paso de giro ---
    p(mov_s(18, 8))                                                   # f18 = paso = vg
    p(lw("t7", V_REC, "t9"))
    p.br(beq, "t7", "zero", to="auto"); p(NOP)
    # recentrando: paso += REC · (ce > 0 ? se : signo(se))
    p(mtc1("zero", 4), mov_s(19, 14))
    p(c_lt_s(4, 15))
    p.br(bc1t, to="rec_ok"); p(NOP)
    fconst(p, 19, 1.0)
    p(c_lt_s(14, 4))
    p.br(bc1f, to="rec_ok"); p(NOP)
    p(neg_s(19, 19))
    p.label("rec_ok")
    fconst(p, 2, REC); p(mul_s(19, 19, 2), add_s(18, 18, 19))
    p(mtc1("zero", 8), swc1(8, V_VG, "t9"))                           # anula la inercia
    fconst(p, 2, 0.999); p(c_lt_s(2, 15))
    p.br(bc1f, to="giro"); p(NOP)
    p(sw("zero", V_REC, "t9"))
    p.br(beq, "zero", "zero", to="giro"); p(NOP)
    # automático: sin tocar el stick ESPERA fotogramas, moviéndose y andando hacia delante (ce > CONO)
    p.label("auto")
    p(slti("t7", "t6", ESPERA))
    p.br(bne, "t7", "zero", to="giro"); p(NOP)
    fconst(p, 2, 0.25); p(c_lt_s(2, 17))
    p.br(bc1f, to="giro"); p(NOP)
    fconst(p, 2, CONO); p(c_lt_s(2, 15))
    p.br(bc1f, to="giro"); p(NOP)
    fconst(p, 2, AUTO); p(mul_s(19, 14, 2), add_s(18, 18, 19))

    # --- aplica el giro (0..2π) ---
    p.label("giro")
    p(lwc1(0, 0x174, "a0"), add_s(0, 0, 18))
    fconst(p, 2, 2 * math.pi); p(mtc1("zero", 4))
    p(c_lt_s(0, 4))
    p.br(bc1f, to="g1"); p(NOP)
    p(add_s(0, 0, 2))
    p.label("g1")
    p(c_lt_s(0, 2))
    p.br(bc1t, to="g2"); p(NOP)
    p(sub_s(0, 0, 2))
    p.label("g2")
    p(swc1(0, 0x160, "a0"), swc1(0, 0x174, "a0"))

    # --- altura y distancia: h += vs (límites), dist = sqrt(R² - h²) ---
    p(lwc1(0, V_H, "t9"), add_s(0, 0, 9))
    fconst(p, 2, H_MIN); p(max_s(0, 0, 2))
    fconst(p, 2, H_MAX); p(min_s(0, 0, 2))
    p(swc1(0, V_H, "t9"), swc1(0, 0x124, "a0"))
    fconst(p, 2, RADIO * RADIO); p(mul_s(1, 0, 0), sub_s(1, 2, 1), sqrt_s(1, 1), swc1(1, 0x128, "a0"))

    p.label("fin")
    p(j(F_ORIG), NOP)
    combate(p)
    mando(p)
    global ETQ
    ETQ = p.etq
    return p.fin()


def main():
    w = construir()
    assert CUEVA + 4 * len(w) <= VARS, "el código pisa las variables"
    out = []
    out.append("gametitle=Star Ocean - Till the End of Time [SLUS-20488/20891] (traduccion espanola v1.0)")
    out.append("")
    out.append("[Camara estilo FFXII]")
    out.append("author=Claude (a peticion de Alex)")
    out.append("description=Camara a media altura detras del personaje, al explorar y en combate. Stick derecho: girar (lados) y subir/bajar. "
               "R3: a la espalda. Al andar hacia delante sin tocar el stick derecho se recoloca sola. "
               "En combate el stick izquierdo se mueve segun la camara. "
               f"Radio {RADIO:.0f}, inclinacion {math.degrees(ANG0):.0f} grados.")
    for i, x in enumerate(w):
        out.append(f"patch=1,EE,{CUEVA + 4 * i:08X},word,{x:08X}")
    out.append(f"patch=1,EE,{VTABLA_ENTRADA:08X},word,{CUEVA:08X}")
    out.append(f"patch=1,EE,{VT_CAM5:08X},word,{ETQ['combate']:08X}")
    out.append(f"patch=1,EE,{SITIO_MANDO:08X},word,{jal(ETQ['mando']):08X}")
    print("\n".join(out))


if __name__ == "__main__":
    main()
