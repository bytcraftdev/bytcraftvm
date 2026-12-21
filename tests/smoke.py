"""Exercise the actual verified-build executable; no reference VM substitution."""
import argparse
import subprocess
from pathlib import Path
from tools.assemble import assemble, packet

ROOT = Path(__file__).resolve().parents[1]


def cases():
    def example(name):
        return (ROOT / "examples" / (name + ".asm")).read_text()

    def c(name, source, status, steps, fuel=1000, word=0, emit=False, value=None, output=()):
        code = assemble(source) if isinstance(source, str) else source
        return name, packet(code, fuel, word, emit), status, steps, fuel, value, list(output)

    yield c("fibonacci", example("fibonacci"), "Ok", 138, word=10, value=55)
    yield c("fibonacci zero", example("fibonacci"), "Ok", 8, value=0)
    yield c("loop", example("safe_loop_trap"), "OutOfFuel", 20, fuel=20)
    yield c("oob load", example("oob_attempt"), "OutOfBoundsMemory", 1)
    yield c("oob store", "PUSH 1\nSTORE 64", "OutOfBoundsMemory", 2)
    yield c("last memory word", "PUSH 7\nSTORE 63\nLOAD 63\nHALT", "Ok", 4, value=7)
    yield c("zero fuel invalid opcode", bytes([255, 0]), "InvalidOpcode", 0, fuel=0)
    yield c("halt after fuel", "PUSH 7\nHALT", "OutOfFuel", 1, fuel=1)
    yield c("zero fuel", "HALT", "OutOfFuel", 0, fuel=0)
    yield c("exact fuel", "HALT", "Ok", 1, fuel=1, value=0)
    yield c("fallthrough", "PUSH 3", "InvalidJump", 2)
    yield c("unknown opcode", bytes([255, 0]), "InvalidOpcode", 0)
    yield c("unreachable unknown", bytes([11, 0, 255, 0]), "InvalidOpcode", 0)
    yield c("invalid immediate", bytes([11, 1]), "InvalidProgram", 0)
    yield c("empty program", b"", "InvalidProgram", 0)
    yield c("invalid jump", bytes([9, 1]), "InvalidJump", 0)
    yield c("underflow", "POP", "StackUnderflow", 1)
    yield c("dup underflow", "DUP", "StackUnderflow", 1)
    yield c("binary underflow", "PUSH 1\nADD", "StackUnderflow", 2)
    yield c("overflow", "PUSH 1\n"*65, "StackOverflow", 65)
    yield c("stack exact capacity", "PUSH 1\n"*64+"HALT", "Ok", 65, value=1)
    yield c("divide zero", "PUSH 1\nPUSH 0\nDIV", "DivideByZero", 3)
    yield c("division", "PUSH 7\nPUSH 2\nDIV\nHALT", "Ok", 4, value=3)
    yield c("wrapping sub", "PUSH 0\nPUSH 1\nSUB\nHALT", "Ok", 4, value=2**32-1)
    yield c("wrapping add", "LOAD 0\nPUSH 1\nADD\nHALT", "Ok", 4, word=2**32-1, value=0)
    yield c("wrapping mul", "LOAD 0\nPUSH 2\nMUL\nHALT", "Ok", 4, word=2**31, value=0)
    yield c("eq", "PUSH 4\nPUSH 4\nEQ\nHALT", "Ok", 4, value=1)
    yield c("lt", "PUSH 4\nPUSH 3\nLT\nHALT", "Ok", 4, value=0)
    yield c("emit denied", example("emit"), "CapabilityDenied", 3)
    yield c("emit enabled", example("emit"), "Ok", 4, emit=True, value=42, output=[42])
    yield c("emit underflow", "EMIT", "StackUnderflow", 1, emit=True)
    yield c("output exact capacity", "PUSH 5\nEMIT\n"*32+"HALT", "Ok", 65, emit=True, value=0, output=[5]*32)
    yield c("output full", "PUSH 5\nEMIT\n"*33, "OutputFull", 66, emit=True, output=[5]*32)
    yield c("memory zero initialized", "LOAD 1\nHALT", "Ok", 2, word=99, value=0)
    yield c("largest jump", "JMP 255\n"+"HALT\n"*255, "Ok", 2, value=0)


def run_case(executable, case):
    name, request, status, steps, fuel, value, output = case
    def execute():
        return subprocess.run([str(executable)], input=request, capture_output=True,
                              timeout=10, check=True).stdout.decode("utf-8")
    expected = [f"status={status}"]
    if value is not None:
        expected.append(f"value={value}")
    expected.extend([f"steps={steps}", f"remaining={fuel-steps}"])
    expected.extend(f"emit={word}" for word in output)
    actual = execute().splitlines()
    repeated = execute().splitlines()
    if actual != expected or repeated != expected:
        raise AssertionError(f"{name}: expected {expected!r}, got {actual!r} then {repeated!r}")
    print(f"PASS {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    executable = args.executable.resolve()
    for case in cases():
        run_case(executable, case)
    for request in [b"", packet(b"\x00", 10), packet(bytes(514), 10),
                    packet(b"", 0)[:8]+b"\x02"]:
        result = subprocess.run([str(executable)], input=request, capture_output=True, timeout=10)
        if result.returncode != 2 or result.stdout.splitlines() != [b"status=InvalidPacket"]:
            raise AssertionError("malformed packet was not rejected")
    print("PASS malformed packets")


if __name__ == "__main__":
    main()

