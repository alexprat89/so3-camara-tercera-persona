#!/usr/bin/env python3
"""Mini desensamblador MIPS R5900 (EE de PS2) para estudiar la RAM de los estados .p2s.

Autor: Claude · 2026-12-05 · Proyecto FFX cámara en tercera persona (SCES-50494, PCSX2 v2.8.2)
Sin dependencias externas. Solo LEE. Cubre las instrucciones más comunes (enteras, FPU/COP1,
cargas/almacenes de 128 bits y lo básico de COP2/VU0 macro); el resto sale como ".word".

Uso como módulo:
    from mips_ee import cargar_ram, dis
    ram = cargar_ram("estado.p2s")
    for linea in dis(ram, 0x00123400, 40): print(linea)
Uso directo:
    python3 -I mips_ee.py estado.p2s 0xDIRECCION [n_instrucciones]
"""
import struct
import sys
import zipfile

R = ["zero", "at", "v0", "v1", "a0", "a1", "a2", "a3", "t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7",
     "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "t8", "t9", "k0", "k1", "gp", "sp", "fp", "ra"]

MEM = {0x20: "lb", 0x21: "lh", 0x23: "lw", 0x24: "lbu", 0x25: "lhu", 0x27: "lwu", 0x37: "ld", 0x1E: "lq",
       0x28: "sb", 0x29: "sh", 0x2B: "sw", 0x3F: "sd", 0x1F: "sq",
       0x31: "lwc1", 0x39: "swc1", 0x36: "lqc2", 0x3E: "sqc2"}
IMM = {0x08: "addi", 0x09: "addiu", 0x0A: "slti", 0x0B: "sltiu", 0x0C: "andi", 0x0D: "ori", 0x0E: "xori",
       0x18: "daddi", 0x19: "daddiu"}
BR = {0x04: "beq", 0x05: "bne", 0x14: "beql", 0x15: "bnel"}
BRZ = {0x06: "blez", 0x07: "bgtz", 0x16: "blezl", 0x17: "bgtzl"}
SPECIAL = {0x20: "add", 0x21: "addu", 0x22: "sub", 0x23: "subu", 0x24: "and", 0x25: "or", 0x26: "xor",
           0x27: "nor", 0x2A: "slt", 0x2B: "sltu", 0x2D: "daddu", 0x2F: "dsubu", 0x0A: "movz", 0x0B: "movn",
           0x18: "mult", 0x19: "multu", 0x1A: "div", 0x1B: "divu", 0x10: "mfhi", 0x12: "mflo"}
FPU_S = {0x00: "add.s", 0x01: "sub.s", 0x02: "mul.s", 0x03: "div.s", 0x04: "sqrt.s", 0x05: "abs.s",
         0x06: "mov.s", 0x07: "neg.s", 0x16: "rsqrt.s", 0x18: "adda.s", 0x1A: "mula.s", 0x1C: "madd.s",
         0x1D: "msub.s", 0x24: "cvt.w.s", 0x28: "max.s", 0x29: "min.s", 0x30: "c.f.s", 0x32: "c.eq.s",
         0x34: "c.lt.s", 0x36: "c.le.s"}


def cargar_ram(ruta):
    with zipfile.ZipFile(ruta) as z:
        return z.read("eeMemory.bin")


def palabra(ram, dir_):
    return struct.unpack_from("<I", ram, dir_ & 0x01FFFFFF)[0]


def s16(x):
    return x - 0x10000 if x & 0x8000 else x


def decodifica(w, pc):
    op = w >> 26
    rs, rt, rd = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
    sa, fn, imm = (w >> 6) & 31, w & 63, w & 0xFFFF
    if w == 0:
        return "nop"
    if op == 0:
        if fn == 0x00:
            return f"sll {R[rd]}, {R[rt]}, {sa}"
        if fn == 0x02:
            return f"srl {R[rd]}, {R[rt]}, {sa}"
        if fn == 0x03:
            return f"sra {R[rd]}, {R[rt]}, {sa}"
        if fn == 0x08:
            return f"jr {R[rs]}"
        if fn == 0x09:
            return f"jalr {R[rd]}, {R[rs]}"
        if fn in SPECIAL:
            return f"{SPECIAL[fn]} {R[rd]}, {R[rs]}, {R[rt]}"
        return f".word 0x{w:08X}"
    if op == 0x01:
        n = {0: "bltz", 1: "bgez", 2: "bltzl", 3: "bgezl", 0x11: "bgezal"}.get(rt, "regimm")
        return f"{n} {R[rs]}, 0x{pc + 4 + s16(imm) * 4:08X}"
    if op in (0x02, 0x03):
        return f"{'j' if op == 2 else 'jal'} 0x{((pc + 4) & 0xF0000000) | ((w & 0x3FFFFFF) << 2):08X}"
    if op in BR:
        return f"{BR[op]} {R[rs]}, {R[rt]}, 0x{pc + 4 + s16(imm) * 4:08X}"
    if op in BRZ:
        return f"{BRZ[op]} {R[rs]}, 0x{pc + 4 + s16(imm) * 4:08X}"
    if op == 0x0F:
        return f"lui {R[rt]}, 0x{imm:04X}"
    if op in IMM:
        v = imm if op in (0x0C, 0x0D, 0x0E) else s16(imm)
        return f"{IMM[op]} {R[rt]}, {R[rs]}, {v:#x}" if v >= 0 else f"{IMM[op]} {R[rt]}, {R[rs]}, -{-v:#x}"
    if op in MEM:
        n = MEM[op]
        if n in ("lwc1", "swc1"):
            t = f"$f{rt}"
        elif n in ("lqc2", "sqc2"):
            t = f"vf{rt}"
        else:
            t = R[rt]
        return f"{n} {t}, {s16(imm)}({R[rs]})"
    if op == 0x11:  # COP1
        if rs == 0x00:
            return f"mfc1 {R[rt]}, $f{rd}"
        if rs == 0x04:
            return f"mtc1 {R[rt]}, $f{rd}"
        if rs == 0x08:
            return f"bc1{'t' if rt & 1 else 'f'}{'l' if rt & 2 else ''} 0x{pc + 4 + s16(imm) * 4:08X}"
        if rs == 0x10 and fn in FPU_S:
            fs, ft, fd = rd, rt, sa
            return f"{FPU_S[fn]} $f{fd}, $f{fs}, $f{ft}"
        if rs == 0x14 and fn == 0x20:
            return f"cvt.s.w $f{sa}, $f{rd}"
    if op == 0x12:  # COP2 (VU0 macro)
        if rs == 0x01:
            return f"qmfc2 {R[rt]}, vf{rd}"
        if rs == 0x05:
            return f"qmtc2 {R[rt]}, vf{rd}"
        return f"cop2 0x{w & 0x1FFFFFF:07X}"
    if op == 0x1C:  # MMI
        return f"mmi 0x{w:08X}"
    return f".word 0x{w:08X}"


def dis(ram, inicio, n):
    out = []
    for k in range(n):
        pc = inicio + 4 * k
        w = palabra(ram, pc)
        out.append(f"{pc:08X}: {w:08X}  {decodifica(w, pc)}")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    ram = cargar_ram(sys.argv[1])
    for linea in dis(ram, int(sys.argv[2], 16), int(sys.argv[3], 0) if len(sys.argv) > 3 else 40):
        print(linea)
