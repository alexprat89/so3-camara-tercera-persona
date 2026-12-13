#!/usr/bin/env python3
"""Cliente PINE mínimo para PCSX2 (leer/escribir la RAM del EE en directo).

Autor: Claude · 2026-12-05 · Proyecto FFX cámara en tercera persona (SCES-50494, PCSX2 v2.8.2)
Requiere `EnablePINE = true` en PCSX2.ini (copia del original en copias/config-pcsx2-...).
En macOS el socket está en $TMPDIR/pcsx2.sock (ranura 28011 = nombre por defecto).
Sin dependencias externas.

Uso:
    from pine import Pine
    p = Pine(); p.r32(0x0030BDD0); p.rf(0x00307EC0, 3); p.w32(addr, valor); p.wf(addr, 1.5)
"""
import os
import socket
import struct

OP_R8, OP_R16, OP_R32, OP_R64 = 0, 1, 2, 3
OP_W8, OP_W16, OP_W32, OP_W64 = 4, 5, 6, 7
OP_VERSION, OP_SAVESTATE, OP_LOADSTATE, OP_TITLE, OP_ID, OP_UUID, OP_GAMEVER, OP_STATUS = 8, 9, 0xA, 0xB, 0xC, 0xD, 0xE, 0xF


class Pine:
    def __init__(self, ruta=None):
        ruta = ruta or os.path.join(os.environ.get("TMPDIR", "/tmp"), "pcsx2.sock")
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(ruta)

    def _cmd(self, payload, resp_len):
        self.s.sendall(struct.pack("<I", len(payload) + 4) + payload)
        datos = b""
        while len(datos) < 4:
            datos += self.s.recv(4096)
        total = struct.unpack_from("<I", datos)[0]
        while len(datos) < total:
            datos += self.s.recv(4096)
        if datos[4] != 0:
            raise IOError("PINE devolvió error")
        return datos[5:]

    def r32(self, a):
        return struct.unpack("<I", self._cmd(struct.pack("<BI", OP_R32, a), 4))[0]

    def r8(self, a):
        return self._cmd(struct.pack("<BI", OP_R8, a), 1)[0]

    def w32(self, a, v):
        self._cmd(struct.pack("<BII", OP_W32, a, v & 0xFFFFFFFF), 0)

    def w8(self, a, v):
        self._cmd(struct.pack("<BIB", OP_W8, a, v & 0xFF), 0)

    def rf(self, a, n=1):
        v = [struct.unpack("<f", struct.pack("<I", self.r32(a + 4 * i)))[0] for i in range(n)]
        return v if n > 1 else v[0]

    def wf(self, a, v):
        self.w32(a, struct.unpack("<I", struct.pack("<f", v))[0])

    def leer(self, a, n):
        return b"".join(struct.pack("<I", self.r32(a + 4 * i)) for i in range(n // 4))

    def estado(self):
        return struct.unpack("<I", self._cmd(struct.pack("<B", OP_STATUS), 4))[0]  # 0 corriendo, 1 pausa, 2 apagado

    def guardar_estado(self, ranura):
        self._cmd(struct.pack("<BB", OP_SAVESTATE, ranura), 0)

    def cargar_estado(self, ranura):
        self._cmd(struct.pack("<BB", OP_LOADSTATE, ranura), 0)
