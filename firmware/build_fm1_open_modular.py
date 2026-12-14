#!/usr/bin/env python3
"""
Linux pi32v2 Compiler & .fwsc Packager for FM-1 Modular Open Firmware
(Based on M-VAVE fm1_open V14 SDK + custom modular rack DSP engine)

Compiles `vendor/fm1/fm1_open/app` overlaid with our modular rack C sources in
`firmware/overlay/` using the JieLi Linux pi32v2 toolchain (`~/.jieli/toolchain`),
links against `vendor/fm1/fm1_open/sdk/lib/libfm1_engine.a`, and packages a
flashable / fm1-emu-bootable `build/FM1_MODULAR_OPEN.fwsc`.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FM1_OPEN = ROOT / "vendor" / "fm1" / "fm1_open"
OVERLAY_DIR = ROOT / "firmware" / "overlay"
GENERATED_H = ROOT / "build" / "generated" / "generated_fm1_modular.h"
BUILD_DIR = ROOT / "build" / "fm1_open_modular"
TOOLCHAIN = Path(os.environ.get("JIELI_TOOLCHAIN", str(Path.home() / ".jieli/toolchain")))
PI32_BIN = TOOLCHAIN / "pi32v2" / "bin"

# --- FM-1 .fwsc Packager (clean Python port of sdk/Package.cs, MIT) ---
AREA = 0x4000
ENTRY_POINT = 0x02000120
APP_DATA = 0x120
FLASH_LIMIT = 0xFF000
USER_SIZE = 536576
BT_SIZE = 4096
MINIMUM_VM = 32768
PUBLIC_CODE = 0x980F


def _make_crc_table() -> list[int]:
    table = []
    for i in range(256):
        v = i << 8
        for _ in range(8):
            v = ((v << 1) ^ (0x1021 if (v & 0x8000) else 0)) & 0xFFFF
        table.append(v)
    return table


CRC_TABLE = _make_crc_table()


def jl_crc(data: bytes | bytearray, begin: int = 0, length: int | None = None) -> int:
    if length is None:
        length = len(data) - begin
    val = 0
    for b in data[begin : begin + length]:
        val = ((val << 8) ^ CRC_TABLE[((val >> 8) ^ b) & 0xFF]) & 0xFFFF
    return val


def jl_cipher(buf: bytearray, begin: int, length: int, state: int) -> None:
    st = state & 0xFFFF
    for idx in range(begin, begin + length):
        buf[idx] ^= st & 0xFF
        st = ((st << 1) ^ (0x1021 if (st & 0x8000) else 0)) & 0xFFFF


def round_up(size: int, align: int) -> int:
    return (size + align - 1) & ~(align - 1)


def put_num(buf: bytearray, offset: int, value: int, width: int) -> None:
    for n in range(width):
        buf[offset + n] = (value >> (8 * n)) & 0xFF


def put_record(
    buf: bytearray,
    offset: int,
    name: str,
    crc: int,
    address: int,
    size: int,
    attributes: int,
    last: int,
    extra: int | None = None,
) -> None:
    buf[offset : offset + 32] = b"\x00" * 32
    put_num(buf, offset + 2, crc, 2)
    put_num(buf, offset + 4, address, 4)
    put_num(buf, offset + 8, size, 4)
    put_num(buf, offset + 12, attributes, 2)
    put_num(buf, offset + 14, last, 2)
    for n in range(16, 32):
        buf[offset + n] = 0xFF
    nb = name.encode("ascii")
    buf[offset + 16 : offset + 16 + len(nb)] = nb
    buf[offset + 16 + len(nb)] = 0
    if extra is not None:
        put_num(buf, offset + 28, extra, 4)
    put_num(buf, offset, jl_crc(buf, offset + 2, 30), 2)


def encode_boot(plain: bytes) -> bytearray:
    result = bytearray(plain)
    banks = struct.unpack_from("<H", plain, 0)[0]
    prev_end = banks * 16
    for i in range(banks):
        hdr = i * 16
        length = struct.unpack_from("<H", plain, hdr + 2)[0]
        start = struct.unpack_from("<I", plain, hdr + 8)[0]
        if length == 0 or start < prev_end or start > len(plain) - length:
            raise ValueError("Invalid boot bank layout")
        jl_cipher(result, hdr, 16, 0xFFFF)
        jl_cipher(result, start, length, 0xFFFF)
        prev_end = start + length
    return result


def package_fwsc(app_bin: bytes, pack_dir: Path, out_path: Path, product: str = "FM-1_8000014") -> dict:
    boot = (pack_dir / "uboot.boot").read_bytes()
    config = (pack_dir / "boot-config.bin").read_bytes()
    tool = (pack_dir / "cfg_tool.bin").read_bytes()
    loader = (pack_dir / "ota.bin").read_bytes()

    image_size = round_up(AREA + APP_DATA + len(app_bin) + len(tool) + 64, 4096)
    user_at = FLASH_LIMIT - USER_SIZE
    vm_end = user_at - BT_SIZE
    if image_size > vm_end - MINIMUM_VM:
        raise ValueError(f"App image too large: {len(app_bin)} bytes (image_size={image_size}, max={vm_end - MINIMUM_VM})")

    img = bytearray(b"\xff" * image_size)
    settings = bytearray(34 + len(config))
    for bit in range(16):
        settings[bit] = 16
        settings[16 + bit] = 16 ^ (0xFF if ((PUBLIC_CODE >> bit) & 1) == 0 else 0)
    put_num(settings, 32, jl_crc(settings, 0, 32), 2)
    settings[34 : 34 + len(config)] = config

    hdr0 = bytes([
        0, 0, 0x20, 2, 0x2F, 0x10, 0x4C, 0xC9, 0, 0xF0, 0x0F, 0, 0x10, 0x10, 0xA4, 0xFF,
        0x4E, 0x5D, 0x0B, 0x41, 0xE0, 0xCD, 0x78, 0x1D, 0xC8, 0x56, 0x41, 0x7F, 0xB3, 0x67, 0xCF, 0x9F,
    ])
    img[0:32] = hdr0
    put_num(img, 0, jl_crc(img, 2, 30), 2)

    config_at = 160 + len(boot)
    put_record(img, 32, "uboot.boot", jl_crc(boot), 160, len(boot), 0, 0)
    put_record(img, 64, "isd_config.ini", jl_crc(settings), config_at, len(settings), 0x8002, 0)
    put_record(img, 96, "app_dir_head", 0xFFFF, AREA, 0xFFFFFFFF, 0xFF81, 0)
    put_record(img, 128, "key_mac", 0xFFFF, FLASH_LIMIT, 4096, 0x0112, 0xFFFF)
    for p in range(0, 160, 32):
        jl_cipher(img, p, 32, 0xFFFF)

    img[160 : 160 + len(boot)] = encode_boot(boot)
    img[config_at : config_at + len(settings)] = settings

    payload_size = APP_DATA + len(app_bin) + len(tool)
    app_off = AREA + APP_DATA
    img[app_off : app_off + len(app_bin)] = app_bin
    img[app_off + len(app_bin) : app_off + len(app_bin) + len(tool)] = tool

    put_record(img, AREA + 32, "app.bin", jl_crc(app_bin), APP_DATA, len(app_bin), 0xFF82, 0)
    put_record(img, AREA + 64, "cfg_tool.bin", jl_crc(tool), APP_DATA + len(app_bin), len(tool), 0xFF82, 0)
    put_record(img, AREA + 96, "VM", 0xFFFF, image_size, vm_end - image_size, 0x8112, 0, MINIMUM_VM)
    put_record(img, AREA + 128, "PRCT", 0xFFFF, 0, image_size, 0x8292, 0, 0x45444F43)
    put_record(img, AREA + 160, "BTIF", 0xFFFF, vm_end, BT_SIZE, 0x8192, 1, 0x4F545541)
    put_record(img, AREA, "app_area_head", jl_crc(img, AREA + 32, payload_size - 32), ENTRY_POINT, payload_size, 0xFF83, 0)

    reserved = AREA + payload_size
    put_record(img, reserved + 32, "USER", 0xFFFF, FLASH_LIMIT - USER_SIZE, USER_SIZE, 0x8192, 1, 0x4F545541)
    put_record(img, reserved, "EXT_RESERVED", jl_crc(img, reserved + 32, 32), 32, 64, 0xFF93, 1)

    for p in range(0, payload_size + 64, 32):
        jl_cipher(img, AREA + p, min(32, payload_size + 64 - p), PUBLIC_CODE ^ (p >> 2))

    # Wrap flash.bin + ota.bin into .fwsc
    loader_at = 1024 + round_up(len(img), 32)
    total = loader_at + round_up(len(loader), 32)
    ufw = bytearray(b"\xff" * total)
    ufw[0:224] = b"\x00" * 224
    files = [bytes(img), loader]
    names = ["flash.bin", "ota.bin"]
    for i, (fdata, fname) in enumerate(zip(files, names)):
        rec = 64 + i * 80
        put_num(ufw, rec, 0 if i == 0 else 100, 2)
        put_num(ufw, rec + 2, i, 2)
        put_num(ufw, rec + 4, jl_crc(fdata), 2)
        put_num(ufw, rec + 8, 1024 if i == 0 else loader_at, 4)
        put_num(ufw, rec + 12, len(fdata), 4)
        put_num(ufw, rec + 16, round_up(len(fdata), 32), 4)
        nb = fname.encode("ascii")
        ufw[rec + 64 : rec + 64 + len(nb)] = nb
        jl_cipher(ufw, rec, 80, 0xFFFF)

    put_num(ufw, 4, total, 4)
    put_num(ufw, 8, 2, 2)
    put_num(ufw, 10, 4, 2)
    put_num(ufw, 12, 512, 4)
    ufw[16:22] = b"AC791N"
    put_num(ufw, 2, jl_crc(ufw, 64, 160), 2)
    put_num(ufw, 0, jl_crc(ufw, 2, 62), 2)
    jl_cipher(ufw, 0, 64, 0xFFFF)
    ufw[1024 : 1024 + len(img)] = img
    ufw[loader_at : loader_at + len(loader)] = loader

    out = bytearray(total + 20)
    dst = 0
    for src in range(total):
        out[dst] = ufw[src]
        dst += 1
        if src < 940 and (src + 1) % 47 == 0:
            idx = src // 47
            out[dst] = (ord(product[idx]) + idx + 1) & 0xFF if idx < len(product) else 125
            dst += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(out)
    return {
        "ok": True,
        "fwsc": str(out_path),
        "bytes": len(out),
        "fwsc_bytes": len(out),
        "app_bytes": len(app_bin),
        "flash_bin_size": image_size,
        "vm_free_bytes": vm_end - image_size,
        "sha256": hashlib.sha256(out).hexdigest(),
    }


def run(cmd: list[str], cwd: Path) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)
    if proc.returncode != 0:
        print("COMMAND FAILED:", " ".join(cmd), file=sys.stderr)
        print(proc.stdout[-2000:], file=sys.stderr)
        print(proc.stderr[-3000:], file=sys.stderr)
        raise SystemExit(proc.returncode)


def build_firmware() -> dict:
    clang = PI32_BIN / "clang"
    ld = PI32_BIN / "ld"
    objcopy = PI32_BIN / "objcopy"
    gold = PI32_BIN / "LLVMgold.so"
    if not clang.exists():
        raise FileNotFoundError(f"JieLi pi32v2 clang not found at {clang}")
    if not FM1_OPEN.exists():
        raise FileNotFoundError(f"fm1_open template not found at {FM1_OPEN}")

    obj_dir = BUILD_DIR / "obj"
    gen_dir = BUILD_DIR / "generated"
    if obj_dir.exists():
        shutil.rmtree(obj_dir)
    obj_dir.mkdir(parents=True, exist_ok=True)
    gen_dir.mkdir(parents=True, exist_ok=True)

    # Ensure generated modular rack header exists (fallback default if studio hasn't exported yet)
    if not GENERATED_H.exists():
        GENERATED_H.parent.mkdir(parents=True, exist_ok=True)
        GENERATED_H.write_text(
            "#pragma once\n#define FM1_MODULAR_MODULE_COUNT 0\n#define FM1_MODULAR_CABLE_COUNT 0\n#define FM1_MODULAR_PAGE_COUNT 0\n",
            encoding="utf-8",
        )

    sdk = FM1_OPEN / "sdk"
    app = FM1_OPEN / "app"
    include_dirs = [
        OVERLAY_DIR,
        GENERATED_H.parent,
        sdk / "include",
        sdk / "include" / "libc",
        app / "synth",
        sdk / "config",
        app,
        app / "board",
    ]
    base_flags = [
        "-target", "pi32v2", "-integrated-as", "-mcpu=r3", "-mfprev1",
        "-Wuninitialized", "-Wno-invalid-noreturn", "-fno-common", "-flto",
        "-fallow-pointer-null", "-fprefer-gnu-section", "-femulated-tls",
        "-Wno-shift-negative-value", "-Wframe-larger-than=2560", "-fms-extensions",
        "-fno-unwind-tables", "-ffunction-sections", "-fdata-sections",
        "-fmessage-length=0", "-cl-single-precision-constant",
        "-mllvm", "-pi32v2-large-program=true", "-D__GCC_PI32V2__", "-DFM1_MODULAR_OPEN=1", "-O2",
    ] + [f"-I{d}" for d in include_dirs]

    # Collect app/*.c sources (allowing firmware/overlay/ to override any app file cleanly)
    sources: list[tuple[str, Path]] = []
    for p in sorted(app.rglob("*")):
        if p.is_file() and p.suffix in (".c", ".S"):
            rel = p.relative_to(FM1_OPEN).as_posix()
            if rel.startswith("app/synth/"):
                continue
            override = OVERLAY_DIR / rel
            sources.append((rel, override if override.exists() else p))

    # Add extra custom modular firmware C sources from firmware/overlay/modular/
    mod_dir = OVERLAY_DIR / "modular"
    if mod_dir.exists():
        for p in sorted(mod_dir.glob("*.c")):
            sources.append((f"modular/{p.name}", p))

    objects: list[str] = []
    oz_set = {
        "app/project.c", "app/transfer.c", "app/samples.c", "app/screen.c",
        "app/presets.c", "app/midi_router.c", "app/fm_factory.c", "app/fm_library.c",
    }
    nolto_set = {"app/screen.c", "app/transfer.c", "app/midi_router.c", "app/audio_output.c"}

    for idx, (rel, src_path) in enumerate(sources):
        out_obj = f"obj/{idx}_{rel.replace('/', '_')}.obj"
        opts = list(base_flags)
        if rel in nolto_set or rel.startswith("modular/"):
            opts.append("-fno-lto")
        if rel == "app/board/panel.c":
            opts.extend(["-fno-lto", "-fno-pic"])
        opts.extend(["-fwrapv", "-fno-fast-math", "-ffp-contract=off"])
        if rel in oz_set:
            opts.append("-Oz")
        if rel == "app/screen.c":
            opts.append("-fno-inline-functions")
        run([str(clang)] + opts + ["-c", str(src_path), "-o", out_obj], cwd=BUILD_DIR)
        objects.append(out_obj)

    # Generate build_identity.c
    product = "FM-1_8000014"
    build_id = hashlib.sha256(f"FM1_MODULAR_OPEN:{GENERATED_H.read_text(encoding='utf-8')}".encode()).digest()
    id_bytes = ",".join(f"0x{b:02x}" for b in build_id)
    id_c = gen_dir / "build_identity.c"
    id_c.write_text(
        '#include "layout.h"\n'
        f"const struct fm1_firmware_layout fm1_layout = {{{USER_SIZE}U, 7U}};\n"
        f"const unsigned char fm1_build_id[32] = {{{id_bytes}}};\n"
        f'const unsigned char fm1_update_identity[27] = "{product}";\n',
        encoding="utf-8",
    )
    run([str(clang)] + base_flags + ["-c", str(id_c), "-o", "obj/build_identity.obj"], cwd=BUILD_DIR)
    objects.append("obj/build_identity.obj")

    # Generate linker script
    linker_txt = (
        (sdk / "config" / "linker.ld.in")
        .read_text(encoding="utf-8")
        .replace("@SBC_DECODER@", "sbc_decoder\n")
        .replace("@ACL_TX_EXTRA@", " + 1024")
        .replace("@ACL_RX_EXTRA@", " + 4096")
    )
    (gen_dir / "linker").write_text(linker_txt, encoding="utf-8")

    # Link ELF
    link_args = (
        ["--plugin", str(gold), "-o", "sdk.elf"]
        + objects
        + [
            "-flto",
            "--plugin-opt=-pi32v2-always-use-itblock=false",
            "--plugin-opt=-enable-ipra=true",
            "--plugin-opt=-pi32v2-merge-max-offset=4096",
            "--plugin-opt=-pi32v2-enable-simd=true",
            "--plugin-opt=mcpu=r3",
            "--plugin-opt=-global-merge-on-const",
            "--plugin-opt=-inline-threshold=5",
            "--plugin-opt=-inline-max-allocated-size=32",
            "--plugin-opt=-inline-normal-into-special-section=true",
            "--plugin-opt=-dont-used-symbol-list=malloc,free,sprintf,printf,puts,putchar",
            "--plugin-opt=-pi32v2-enable-rep-memop",
            "--plugin-opt=-emulated-tls",
            "--sort-common",
            "--plugin-opt=-pi32v2-large-program=true",
            "--plugin-opt=-pi32v2-csync-before-rti=true",
            "--start-group",
            "--whole-archive", str(sdk / "lib" / "libfm1_engine.a"), "--no-whole-archive",
            str(sdk / "lib" / "libc.a"),
            str(sdk / "lib" / "libcompiler_rt.a"),
            "--end-group",
            "--gc-sections",
            "-Tgenerated/linker",
            "-M=sdk.map",
            "--undefined=connectivity_wl82_bluetooth_start",
            "--undefined=audio_app_bluetooth_open",
            "--undefined=bt_get_local_name",
            "--undefined=bt_get_mac_addr",
        ]
    )
    run([str(ld)] + link_args, cwd=BUILD_DIR)

    # Extract binary sections and package .fwsc
    elf_path = BUILD_DIR / "sdk.elf"
    entry = struct.unpack_from("<I", elf_path.read_bytes(), 24)[0]
    if entry != ENTRY_POINT:
        raise RuntimeError(f"Unexpected ELF entry 0x{entry:08x}, expected 0x{ENTRY_POINT:08x}")

    app_image = bytearray()
    for sec in ("text", "data", "ram0_data", "cache_ram_data"):
        sec_bin = gen_dir / f"{sec}.bin"
        run([str(objcopy), "-O", "binary", "-j", f".{sec}", str(elf_path), str(sec_bin)], cwd=BUILD_DIR)
        app_image.extend(sec_bin.read_bytes())

    fwsc_out = ROOT / "build" / "FM1_MODULAR_OPEN.fwsc"
    report = package_fwsc(bytes(app_image), sdk / "tools" / "pack", fwsc_out, product=product)
    report["elf"] = str(elf_path)
    (BUILD_DIR / "build_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = build_firmware()
    print(json.dumps(rep, indent=2))
