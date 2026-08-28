from __future__ import annotations

import json
import re
import struct
import subprocess
import tempfile
from bisect import bisect_right
from pathlib import Path


MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_FUNCTION_STARTS = 0x26


def _thin(binary: Path, destination: Path, architecture: str) -> None:
    subprocess.run(
        [
            "/usr/bin/lipo",
            str(binary),
            "-thin",
            architecture,
            "-output",
            str(destination),
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _sections(data: bytes) -> list[dict]:
    magic, _, _, _, ncmds, _, _, _ = struct.unpack_from("<IiiIIIII", data, 0)
    if magic != MH_MAGIC_64:
        raise ValueError("expected a little-endian 64-bit Mach-O")
    result = []
    cursor = 32
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, cursor)
        if cmd == LC_SEGMENT_64:
            values = struct.unpack_from("<II16sQQQQiiII", data, cursor)
            nsects = values[9]
            section_cursor = cursor + 72
            for _ in range(nsects):
                section = struct.unpack_from(
                    "<16s16sQQIIIIIIII", data, section_cursor
                )
                sectname = section[0].split(b"\0", 1)[0]
                segname = section[1].split(b"\0", 1)[0]
                result.append(
                    {
                        "section": sectname.decode("ascii", errors="replace"),
                        "segment": segname.decode("ascii", errors="replace"),
                        "vm_address": section[2],
                        "size": section[3],
                        "file_offset": section[4],
                    }
                )
                section_cursor += 80
        cursor += cmdsize
    return result


def _cstring_section(data: bytes) -> tuple[int, int, int]:
    for section in _sections(data):
        if section["segment"] == "__TEXT" and section["section"] == "__cstring":
            return section["vm_address"], section["size"], section["file_offset"]
    raise ValueError("missing __TEXT,__cstring")


def _load_thin_data(binary: Path, architecture: str) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        thin = Path(tmp) / f"{architecture}.macho"
        completed = subprocess.run(
            ["/usr/bin/lipo", "-info", str(binary)],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=True,
        )
        if "Non-fat file" in completed.stdout:
            thin.write_bytes(binary.read_bytes())
        else:
            _thin(binary, thin, architecture)
        return thin.read_bytes()


def find_cstrings(
    binary: Path, needles: list[str], architecture: str = "arm64"
) -> dict:
    if architecture not in {"arm64", "x86_64"}:
        raise ValueError(f"unsupported architecture: {architecture}")
    binary = binary.resolve()
    data = _load_thin_data(binary, architecture)
    vm_address, size, file_offset = _cstring_section(data)
    payload = data[file_offset : file_offset + size]
    normalized = [needle.encode("utf-8").lower() for needle in needles]
    matches = []
    cursor = 0
    for raw in payload.split(b"\0"):
        lowered = raw.lower()
        if raw and any(needle in lowered for needle in normalized):
            matches.append(
                {
                    "text": raw.decode("utf-8", errors="replace"),
                    "file_offset": file_offset + cursor,
                    "vm_address": vm_address + cursor,
                }
            )
        cursor += len(raw) + 1
    return {"binary": str(binary), "architecture": architecture, "matches": matches}


def find_literals(
    binary: Path, needles: list[str], architecture: str = "arm64"
) -> dict:
    if architecture not in {"arm64", "x86_64"}:
        raise ValueError(f"unsupported architecture: {architecture}")
    binary = binary.resolve()
    data = _load_thin_data(binary, architecture)
    normalized = [needle.encode("utf-8").lower() for needle in needles]
    matches = []
    for section in _sections(data):
        file_offset = section["file_offset"]
        if file_offset >= len(data) or section["size"] == 0:
            continue
        payload = data[file_offset : min(file_offset + section["size"], len(data))]
        for match in re.finditer(rb"[\x20-\x7e]{4,}", payload):
            raw = match.group(0)
            lowered = raw.lower()
            if not any(needle in lowered for needle in normalized):
                continue
            matches.append(
                {
                    "text": raw.decode("ascii", errors="replace"),
                    "file_offset": file_offset + match.start(),
                    "vm_address": section["vm_address"] + match.start(),
                    "segment": section["segment"],
                    "section": section["section"],
                }
            )
    return {"binary": str(binary), "architecture": architecture, "matches": matches}


def _decode_uleb128(data: bytes, cursor: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while cursor < len(data):
        byte = data[cursor]
        cursor += 1
        value |= (byte & 0x7F) << shift
        if byte & 0x80 == 0:
            return value, cursor
        shift += 7
        if shift > 63:
            raise ValueError("invalid ULEB128 value")
    raise ValueError("truncated ULEB128 value")


def _function_starts(data: bytes) -> list[int]:
    magic, _, _, _, ncmds, _, _, _ = struct.unpack_from("<IiiIIIII", data, 0)
    if magic != MH_MAGIC_64:
        raise ValueError("expected a little-endian 64-bit Mach-O")
    text_vm_address = None
    starts_offset = None
    starts_size = None
    cursor = 32
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, cursor)
        if cmd == LC_SEGMENT_64:
            values = struct.unpack_from("<II16sQQQQiiII", data, cursor)
            segment = values[2].split(b"\0", 1)[0]
            if segment == b"__TEXT":
                text_vm_address = values[3]
        elif cmd == LC_FUNCTION_STARTS:
            _, _, starts_offset, starts_size = struct.unpack_from(
                "<IIII", data, cursor
            )
        cursor += cmdsize
    if text_vm_address is None or starts_offset is None or starts_size is None:
        raise ValueError("missing LC_FUNCTION_STARTS or __TEXT")
    encoded = data[starts_offset : starts_offset + starts_size]
    starts = []
    address = text_vm_address
    cursor = 0
    while cursor < len(encoded):
        delta, cursor = _decode_uleb128(encoded, cursor)
        if delta == 0:
            break
        address += delta
        starts.append(address)
    return starts


def containing_function(
    binary: Path, vm_address: int, architecture: str = "arm64"
) -> dict:
    if architecture not in {"arm64", "x86_64"}:
        raise ValueError(f"unsupported architecture: {architecture}")
    binary = binary.resolve()
    data = _load_thin_data(binary, architecture)
    starts = _function_starts(data)
    index = bisect_right(starts, vm_address) - 1
    if index < 0:
        raise ValueError(f"no function contains 0x{vm_address:x}")
    text_section = next(
        section
        for section in _sections(data)
        if section["segment"] == "__TEXT" and section["section"] == "__text"
    )
    end = (
        starts[index + 1]
        if index + 1 < len(starts)
        else text_section["vm_address"] + text_section["size"]
    )
    if vm_address >= end:
        raise ValueError(f"address 0x{vm_address:x} is outside function starts")
    return {
        "architecture": architecture,
        "index": index,
        "start": starts[index],
        "end": end,
        "size": end - starts[index],
        "function_count": len(starts),
    }


def load_candidate_manifest(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    matches = payload.get("matches", [])
    if not matches:
        raise ValueError("no revoke candidates")
    for match in matches:
        if not isinstance(match.get("vm_address"), int):
            raise ValueError("candidate is missing integer vm_address")
    return matches
