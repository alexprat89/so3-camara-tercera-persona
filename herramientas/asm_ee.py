#!/usr/bin/env python3
"""Mini ensamblador MIPS R5900 para generar el código del parche (.pnach) y pruebas por PINE.

Autor: Claude · 2026-12-05 · Proyecto FFX cámara en tercera persona (SCES-50494, PCSX2 v2.8.2)
Solo cubre las instrucciones que usa el proyecto. Cada función devuelve una palabra de 32 bits.
"""
import struct

REG = {n: i for i, n in enumerate(
    ["zero", "at", "v0", "v1", "a0", "a1", "a2", "a3", "t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7",
     "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "t8", "t9", "k0", "k1", "gp", "sp", "fp", "ra"])}


def _r(x):
    return REG[x] if isinstance(x, str) else x


def _i(op, rs, rt, imm):
    return (op << 26) | (_r(rs) << 21) | (_r(rt) << 16) | (imm & 0xFFFF)


def lui(rt, imm): return _i(0x0F, 0, rt, imm)
def addiu(rt, rs, imm): return _i(0x09, rs, rt, imm)
def ori(rt, rs, imm): return _i(0x0D, rs, rt, imm)
def andi(rt, rs, imm): return _i(0x0C, rs, rt, imm)
def lw(rt, off, rs): return _i(0x23, rs, rt, off)
def sw(rt, off, rs): return _i(0x2B, rs, rt, off)
def lb(rt, off, rs): return _i(0x20, rs, rt, off)
def lbu(rt, off, rs): return _i(0x24, rs, rt, off)
def lh(rt, off, rs): return _i(0x21, rs, rt, off)
def lhu(rt, off, rs): return _i(0x25, rs, rt, off)
def sd(rt, off, rs): return _i(0x3F, rs, rt, off)
def ld(rt, off, rs): return _i(0x37, rs, rt, off)
def lwc1(ft, off, rs): return _i(0x31, rs, ft, off)
def swc1(ft, off, rs): return _i(0x39, rs, ft, off)
def addu(rd, rs, rt): return (_r(rs) << 21) | (_r(rt) << 16) | (_r(rd) << 11) | 0x21
def daddu(rd, rs, rt): return (_r(rs) << 21) | (_r(rt) << 16) | (_r(rd) << 11) | 0x2D
def jr(rs): return (_r(rs) << 21) | 0x08
def jalr(rs, rd="ra"): return (_r(rs) << 21) | (_r(rd) << 11) | 0x09
def j(dest): return (0x02 << 26) | ((dest >> 2) & 0x3FFFFFF)
def jal(dest): return (0x03 << 26) | ((dest >> 2) & 0x3FFFFFF)
NOP = 0


def _b(op, rs, rt, pc, dest):
    off = (dest - (pc + 4)) >> 2
    return _i(op, rs, rt, off)


def beq(rs, rt, pc, dest): return _b(0x04, rs, rt, pc, dest)
def bne(rs, rt, pc, dest): return _b(0x05, rs, rt, pc, dest)
def blez(rs, pc, dest): return _b(0x06, rs, 0, pc, dest)
def bgtz(rs, pc, dest): return _b(0x07, rs, 0, pc, dest)


# FPU (COP1, formato S)
def _f(fn, fd, fs, ft): return (0x11 << 26) | (0x10 << 21) | (ft << 16) | (fs << 11) | (fd << 6) | fn
def add_s(fd, fs, ft): return _f(0x00, fd, fs, ft)
def sub_s(fd, fs, ft): return _f(0x01, fd, fs, ft)
def mul_s(fd, fs, ft): return _f(0x02, fd, fs, ft)
def div_s(fd, fs, ft): return _f(0x03, fd, fs, ft)
def sqrt_s(fd, ft): return _f(0x04, fd, 0, ft)
def mov_s(fd, fs): return _f(0x06, fd, fs, 0)
def neg_s(fd, fs): return _f(0x07, fd, fs, 0)
def c_lt_s(fs, ft): return _f(0x34, 0, fs, ft)
def mtc1(rt, fs): return (0x11 << 26) | (0x04 << 21) | (_r(rt) << 16) | (fs << 11)
def mfc1(rt, fs): return (0x11 << 26) | (0x00 << 21) | (_r(rt) << 16) | (fs << 11)
def bc1t(pc, dest): return (0x11 << 26) | (0x08 << 21) | (1 << 16) | (((dest - (pc + 4)) >> 2) & 0xFFFF)
def bc1f(pc, dest): return (0x11 << 26) | (0x08 << 21) | (0 << 16) | (((dest - (pc + 4)) >> 2) & 0xFFFF)


def fbits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def hi_lo(addr):
    """Devuelve (hi, lo) para lui/offset con signo."""
    lo = addr & 0xFFFF
    hi = (addr >> 16) + (1 if lo & 0x8000 else 0)
    return hi & 0xFFFF, lo


class Prog:
    """Ayuda a construir un bloque de código con etiquetas."""

    def __init__(self, base):
        self.base, self.w, self.etq, self.pend = base, [], {}, []

    @property
    def pc(self):
        return self.base + 4 * len(self.w)

    def __call__(self, *ws):
        self.w.extend(ws)

    def label(self, n):
        self.etq[n] = self.pc

    def br(self, fn, *args, to):
        self.pend.append((len(self.w), fn, args, to))
        self.w.append(0)

    def fin(self):
        for i, fn, args, to in self.pend:
            pc = self.base + 4 * i
            self.w[i] = fn(*args, pc, self.etq[to])
        return self.w


# Añadidos v2 (Claude · 2026-12-05): bytes, valor absoluto, conversiones y mín/máx del EE
def sb(rt, off, rs): return _i(0x28, rs, rt, off)
def abs_s(fd, fs): return _f(0x05, fd, fs, 0)
def max_s(fd, fs, ft): return _f(0x28, fd, fs, ft)
def min_s(fd, fs, ft): return _f(0x29, fd, fs, ft)
def cvt_s_w(fd, fs): return (0x11 << 26) | (0x14 << 21) | (fs << 11) | (fd << 6) | 0x20
def cvt_w_s(fd, fs): return (0x11 << 26) | (0x10 << 21) | (fs << 11) | (fd << 6) | 0x24
