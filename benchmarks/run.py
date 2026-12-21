"""Measure end-to-end executable latency (process startup and pipe I/O included)."""
import argparse
import platform
import statistics
import subprocess
import time
from pathlib import Path
from tools.assemble import assemble, packet

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--fuel", type=int, default=100_000)
    args = parser.parse_args()
    if args.runs < 2 or not 1 <= args.fuel <= 2**32-1:
        parser.error("runs must be >=2 and fuel must be a positive u32")
    exe = str(args.executable.resolve())
    code = assemble((ROOT / "examples/safe_loop_trap.asm").read_text())
    request = packet(code, args.fuel)
    expected = [b"status=OutOfFuel", f"steps={args.fuel}".encode(), b"remaining=0"]

    def once():
        start = time.perf_counter_ns()
        result = subprocess.run([exe], input=request, capture_output=True,
                                check=True, timeout=60)
        end = time.perf_counter_ns()
        if result.stdout.splitlines() != expected:
            raise RuntimeError(f"unexpected VM report: {result.stdout!r}")
        return (end - start) / 1_000_000

    for _ in range(3):
        once()
    times = [once() for _ in range(args.runs)]
    print(f"platform={platform.platform()}")
    print(f"machine={platform.machine()} python={platform.python_version()}")
    print(f"fuel={args.fuel} runs={args.runs} warmups=3")
    print(f"median_ms={statistics.median(times):.3f}")
    print(f"min_ms={min(times):.3f} max_ms={max(times):.3f}")
    print("scope=process-startup+pipe-io+validation+execution")


if __name__ == "__main__":
    main()
