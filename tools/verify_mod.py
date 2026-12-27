#!/usr/bin/env python3
"""Structural verifier for the Last Sword Horizon WASM .hmod package (offline gate).

Checks:
- the 5 core entries exist (horizon-mod.toml, Cargo.lock, Cargo.toml, mod.wasm, src/lib.rs);
  extra entries are allowed only under assets/ and data/ (the mod's textures/data pack).
- manifest id = lastsword, manifest/Cargo version match the expected version.
- toolchain pin is Rust 1.99.1 58cf8f9c...
- mod.wasm sha512 equals the manifest's [wasm] sha512.
- Cargo.toml SDK pin = 2da1c007...
- the wasm exports the Horizon ABI entry points.
"""
import hashlib
import re
import sys
import zipfile
from pathlib import Path

CORE_ENTRIES = ["horizon-mod.toml", "Cargo.lock", "Cargo.toml", "mod.wasm", "src/lib.rs"]
TOOLCHAIN_RE = re.compile(r'^toolchain\s*=\s*"1\.99\.1 58cf8f9c35b355199727627d07ae34a4e2846d67"$', re.M)
SHA_RE = re.compile(r'sha512\s*=\s*"([0-9a-f]{128})"')
SDK_RE = re.compile(r'sdk\s*=\s*"([0-9a-f]{40})"')
EXPECTED_SDK = "2da1c007d805b4090fc10812762944a3d1a59667"
EXPECTED_VERSION = "0.2.0"


def uleb(data, p):
    r = 0
    s = 0
    while True:
        x = data[p]
        p += 1
        r |= (x & 0x7F) << s
        if not x & 0x80:
            return r, p
        s += 7


def wasm_exports(data):
    if data[:4] != b"\0asm" or data[4:8] != b"\x01\0\0\0":
        raise ValueError("bad wasm header")
    p = 8
    out = []
    while p < len(data):
        sid = data[p]
        p += 1
        size, p = uleb(data, p)
        end = p + size
        if sid == 7:
            n, q = uleb(data, p)
            for _ in range(n):
                ln, q = uleb(data, q)
                name = data[q:q + ln].decode("utf-8", "replace")
                q += ln
                kind = data[q]
                q += 1
                _, q = uleb(data, q)
                out.append((name, kind))
        p = end
    return out


def main():
    if len(sys.argv) != 2:
        print("usage: verify_mod.py <file.hmod>")
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"FAIL: no such file: {path}")
        return 1
    problems = []
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        missing = [n for n in CORE_ENTRIES if n not in names]
        if missing:
            problems.append(f"missing core entries: {missing}")
        extra = [n for n in names if n not in CORE_ENTRIES and not (n.startswith("assets/") or n.startswith("data/"))]
        if extra:
            problems.append(f"unexpected entries outside assets/ and data/: {extra}")
        manifest = z.read("horizon-mod.toml").decode("utf-8")
        cargo = z.read("Cargo.toml").decode("utf-8")
        wasm = z.read("mod.wasm")
    if not re.search(r'^id\s*=\s*"lastsword"$', manifest, re.M):
        problems.append("manifest id is not lastsword")
    mver = re.search(r'^version\s*=\s*"([^"]+)"', manifest, re.M)
    cver = re.search(r'^version\s*=\s*"([^"]+)"', cargo, re.M)
    if not mver or not cver or mver.group(1) != cver.group(1) or mver.group(1) != EXPECTED_VERSION:
        problems.append(f"version mismatch or not {EXPECTED_VERSION}")
    if not TOOLCHAIN_RE.search(manifest):
        problems.append("toolchain pin mismatch")
    sha = hashlib.sha512(wasm).hexdigest()
    msha = SHA_RE.search(manifest)
    if not msha or msha.group(1) != sha:
        problems.append("mod.wasm sha512 does not match manifest")
    sdk = SDK_RE.search(cargo)
    if not sdk or sdk.group(1) != EXPECTED_SDK:
        problems.append("Cargo.toml SDK pin missing or wrong")
    try:
        exports = dict(wasm_exports(wasm))
        for sym in ("horizon_hook", "horizon_mod_abi", "horizon_layout", "horizon_in"):
            if sym not in exports:
                problems.append(f"missing wasm export: {sym}")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"wasm parse failed: {exc}")
    if problems:
        print("FAIL: " + "; ".join(problems))
        return 1
    print(f"ok: {path.name} ({path.stat().st_size} bytes, {len(names)} entries, sha512 {sha[:16]}…, wasm exports ok)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())