"""Assemble bytcraftvm's two-byte instruction format; standard library only."""
import argparse
import re
import struct
import sys
from pathlib import Path

OPCODES = {name: i for i, name in enumerate(
    "PUSH POP DUP LOAD STORE ADD SUB MUL DIV JMP JZ HALT EQ LT EMIT".split()
)}
IMMEDIATE = {"PUSH", "LOAD", "STORE", "JMP", "JZ"}
JUMPS = {"JMP", "JZ"}
LABEL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
MAX_SLOTS = 256
MAX_U32 = (1 << 32) - 1


def assemble(source: str) -> bytes:
    """Two-pass assembly. Runtime faults (e.g. LOAD 64) remain representable."""
    labels = {}
    instructions = []
    for line_no, raw in enumerate(source.splitlines(), 1):
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        if ":" in line:
            label, line = (part.strip() for part in line.split(":", 1))
            if not LABEL.fullmatch(label) or label in labels:
                raise ValueError(f"line {line_no}: invalid or duplicate label {label!r}")
            labels[label] = len(instructions)
            if not line:
                continue
        parts = line.split()
        op = parts[0].upper()
        if op not in OPCODES or len(parts) != (2 if op in IMMEDIATE else 1):
            raise ValueError(f"line {line_no}: invalid instruction or operand count")
        instructions.append((line_no, op, parts[1] if len(parts) == 2 else "0"))
        if len(instructions) > MAX_SLOTS:
            raise ValueError("program exceeds 256 instructions")
    if not instructions:
        raise ValueError("empty program")
    code = bytearray()
    for line_no, op, raw in instructions:
        try:
            operand = labels[raw] if op in JUMPS and raw in labels else int(raw, 0)
        except ValueError as exc:
            raise ValueError(f"line {line_no}: invalid operand {raw!r}") from exc
        if not 0 <= operand <= 255:
            raise ValueError(f"line {line_no}: operand must fit in one byte")
        if op in JUMPS and operand >= len(instructions):
            raise ValueError(f"line {line_no}: jump target outside program")
        code.extend((OPCODES[op], operand))
    return bytes(code)


def packet(code: bytes, fuel: int, input_word: int = 0, emit: bool = False) -> bytes:
    """Host request: fuel:u32 LE, input:u32 LE, capability:u8, bytecode."""
    if not 0 <= fuel <= MAX_U32 or not 0 <= input_word <= MAX_U32:
        raise ValueError("fuel and input must be unsigned 32-bit integers")
    return struct.pack("<IIB", fuel, input_word, int(emit)) + code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--fuel", type=lambda s: int(s, 0), default=1000)
    parser.add_argument("--input", type=lambda s: int(s, 0), default=0)
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("--raw", action="store_true", help="omit the request header")
    args = parser.parse_args()
    try:
        code = assemble(args.source.read_text(encoding="utf-8"))
        data = code if args.raw else packet(code, args.fuel, args.input, args.emit)
        sys.stdout.buffer.write(data)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
