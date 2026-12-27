# bytcraftvm

**A tiny sandbox bytecode VM for AI agent tool calls, designed for proved memory safety and termination in Rattle.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![ISA: 15 opcodes](https://img.shields.io/badge/ISA-15%20opcodes-555)
![Verification: passed](https://img.shields.io/badge/verification-passed-brightgreen)

> **Research prototype — proofs passed.** The VM and library have been successfully built with proofs enabled against stock Rattle at commit `3237c14`. All generated proof checks passed, and the smoke tests passed on the resulting executable. The proof-enabled build and testing were independently performed as part of the Bazel packaging integration. This is not a production security certification; review the trusted base and documented limitations before relying on it as a security boundary.

## Why bytcraftvm?

Agents increasingly need to execute small, untrusted computations. Instead of relying only on heuristic checks or starting a heavyweight container for every expression, bytcraftvm reduces the problem to a fixed instruction set, bounded memory and explicit fuel. The aim is an auditable core that never grants guest code implicit access to the host.

```text
 Agent snippet / assembler
          |
          v
 +-------------------------+
 | Bytecode validator      |--- invalid encoding --> Typed result
 +------------+------------+
              |
              v
 +-------------------------+
 | bytcraftvm              |
 |  fuel + arena bounds    |
 |  stack | scratch | emit |
 +------------+------------+
              |
              v
       Typed result + bounded output
```

## At a glance

| Resource | Fixed limit |
|---|---:|
| Bytecode | 256 instructions / 512 bytes |
| Operand stack | 64 unsigned 32-bit words |
| Scratch memory | 64 unsigned 32-bit words |
| Output | 32 unsigned 32-bit words |
| Budget | Host-supplied u32 fuel |
| VM dependencies | Rattle standard library only; no third-party runtime packages |

Each invocation starts from fresh zero-initialized arenas; scratch word 0 receives the host's input. There is no guest heap, pointer arithmetic, file access, clock, random source, networking, threading, or FFI. Host output is a buffer, never an automatic tool invocation.

## Quick start

### 1. Provision Rattle

Rattle is a research-preview toolchain targeting x86-64 Linux. See the upstream [build requirements and bootstrap instructions](https://github.com/anthropics/rattle/tree/main/rattle#building-from-source) and [language guide](https://github.com/anthropics/rattle/blob/main/rattle/docs/GUIDE.md). Bootstrapping can take hours; use a Linux machine with AVX2, sufficient RAM and disk, Rustup, GCC, Bazelisk (as `bazel`), Python 3.10+, and network access.

```sh
# From this repository's parent directory, with your own Rattle checkout:
git clone https://github.com/anthropics/rattle.git
export RATTLE_ROOT="$(realpath rattle)"
(cd "$RATTLE_ROOT/antt" && rustup target add x86_64-unknown-linux-musl)
(cd "$RATTLE_ROOT/rattle" && ./bootstrap.sh)
git -C "$RATTLE_ROOT" rev-parse HEAD
cd bytcraftvm
```

The initial proof-enabled verification was performed against stock Rattle commit `3237c14`. Use this commit to reproduce the reported verification results.

### 2. Verify and build

```sh
bash tools/build-rattle.sh
python3 -m unittest discover -s tests -v
python3 -m tests.smoke build/bytcraftvm
```

The script stages the crate under the upstream Bazel workspace, invokes the normal proof-enabled `bazel build //PACKAGE:bytcraftvm`, and copies the resulting executable. It never uses an unproved build. If the build fails, retain its diagnostics and do not use a binary left over from a prior build; do not treat a failed or skipped proof as a success. The checker may require corrections to generated invariant names, tactic resolution, or other version-specific details.

### 3. Run the examples

```sh
python3 tools/assemble.py examples/fibonacci.asm --input 10 --fuel 1000 | build/bytcraftvm
python3 tools/assemble.py examples/safe_loop_trap.asm --fuel 20 | build/bytcraftvm
python3 tools/assemble.py examples/oob_attempt.asm --fuel 8 | build/bytcraftvm
python3 tools/assemble.py examples/emit.asm --emit | build/bytcraftvm
```

Expected results, not captured execution logs:

| Example | Expected status | Value / output |
|---|---|---|
| Fibonacci | `Ok(55)` | F(10) = 55 |
| Backwards loop | `OutOfFuel` | 20 charged attempts |
| Out-of-bounds load | `OutOfBoundsMemory` | address 64 rejected |
| Authorized emit | `Ok(42)` | one output word: 42 |

The CLI accepts one binary packet per process via stdin and writes line-oriented status fields. VM faults are ordinary typed results (exit 0); malformed transport packets exit 2. The CLI requires EOF. Windows users should run the commands in Linux/WSL2, not a PowerShell binary pipeline.

## Instruction set

Every instruction is `[opcode:u8, operand:u8]`. Jump operands refer to instruction indices, not byte offsets. Unused operand bytes must be zero. Arithmetic uses unsigned 32-bit words; add/sub/mul wrap modulo 2^32, and division truncates toward zero.

The top of the stack is on the right. `a b` means b is popped first.

| Hex | Mnemonic | Stack effect | Additional failure |
|---:|---|---|---|
| 00 | PUSH k | -- k | StackOverflow |
| 01 | POP | a -- | StackUnderflow |
| 02 | DUP | a -- a a | Underflow / Overflow |
| 03 | LOAD i | -- mem[i] | OutOfBoundsMemory / Overflow |
| 04 | STORE i | a -- | OutOfBoundsMemory / Underflow |
| 05 | ADD | a b -- a+b | Underflow |
| 06 | SUB | a b -- a-b | Underflow |
| 07 | MUL | a b -- a*b | Underflow |
| 08 | DIV | a b -- a/b | Underflow / DivideByZero |
| 09 | JMP i | -- | InvalidJump |
| 0A | JZ i | a -- | Underflow / InvalidJump |
| 0B | HALT | unchanged | none; empty returns 0 |
| 0C | EQ | a b -- (a=b) | Underflow |
| 0D | LT | a b -- (a<b) | Underflow |
| 0E | EMIT | a -- | CapabilityDenied / OutputFull / Underflow |

Each dispatch attempt costs exactly one fuel, including HALT, a runtime fault, or an invalid fetch. A failed preflight costs zero guest fuel (it separately scans at most 256 records). When fuel is exhausted, no further instruction is fetched. If the last instruction falls through beyond the program, the next charged attempt returns `InvalidJump`; if no budget remains it returns `OutOfFuel` first.

Preflight rejects empty/oversized programs, unknown opcodes, nonzero unused operands, and invalid static jump targets, including unreachable code. Dynamic stack and scratch bounds are checked at execution time.

## Host integration

The pure entry point is `run(&program, input, max_steps, allow_emit)` in [src/vm.rt](src/vm.rt). The lower-level `step` consumes a state and returns its successor and an optional terminal status; only `run` meters it. The run report contains a tagged status, charged attempts, remaining fuel, fixed output array and live output count. Set `allow_emit` to false by default; the caller, not the guest, owns this capability. Output produced before a later fault remains available and must be treated as untrusted.

The CLI packet format is:

| Offset | Field |
|---:|---|
| 0–3 | Fuel, u32 little-endian |
| 4–7 | Initial scratch word 0, u32 little-endian |
| 8 | EMIT capability, exactly 0 or 1 |
| 9 onward | 0–512 byte instruction stream (even length), EOF |

The assembler is an optional standard-library Python host utility; it is not part of the verified VM core. The transport adapter accepts raw bytecode directly, without requiring the assembler.

## What is proved vs. what is trusted

The following table distinguishes proof targets from established results. The proof-enabled Bazel build passed against stock Rattle commit `3237c14`, including both the executable and library targets.

| Property | Evidence / obligation | Current status |
|---|---|---|
| Total VM termination | `#[total]` on run, step, validator; decreasing fuel and scan measures | Proof checks passed |
| Arena isolation / no OOB | Fixed arrays, guarded indexing, Rattle's generated memory-safety goals, arithmetic lemmas and bounded report postconditions | Proof checks passed |
| Fuel accounting | `charge` contract and run budget equality / upper bound | Proof checks passed |
| Arithmetic safety | Explicit wrapping and unsigned nonzero division guard | Proof checks passed |
| Determinism | Confined transitions, explicit state, no external effects; the low-level step API is unmetered and intended for trusted callers | Structural argument; no full independent refinement theorem |
| Implementation correctness wrt ISA | Instruction semantics and smoke-test vectors | Smoke tests passed; not a complete equivalence proof |
| Host/transport | CLI and assembler, process limits, host policy | Trusted boundary; not covered by core termination claim |
| Toolchain/platform | Rattle front end, AnTT checker, research-preview assumptions, x86-64 Linux model, OS and sufficient host stack | Trusted / upstream assumptions |

Rattle's own verified backend theorem is conditional on its model and trust base. See the upstream [Rattle README](https://github.com/anthropics/rattle/tree/main/rattle) and [AnTT README](https://github.com/anthropics/rattle/tree/main/antt). Even a successful build would not establish precise wall-clock bounds or eliminate side channels, host stack exhaustion, malicious compiler bugs or denial of service across many requests.

### Proof layout

- `src/vm.rt`: executable guards, total functions and AnTT postconditions.
- `proofs/Invariants.antt`: validator and run loop invariants / measures.
- `proofs/Safety.antt`: elementary stack and arena index arithmetic.
- `proofs/Termination.antt`: positive-fuel decrease and budget accounting.
- `proofs/Lib.antt`: candidate default proof tactic and imported lemmas.
- `specs/Lib.antt`: reusable contract vocabulary.

The checker generates the actual program-specific indexing and arithmetic goals; standalone lemmas do not by themselves verify the interpreter. No explicit axioms or proof bypasses are configured.

## Benchmarks

**Not measured.** The repository includes a reproducible, result-checking end-to-end latency harness:

```sh
python3 -m benchmarks.run build/bytcraftvm --runs 30 --fuel 100000
```

See [benchmarks/README.md](benchmarks/README.md) for measurement scope and reporting requirements.

## Development and security

Run the local Python tooling tests with `python -m unittest discover -s tests -v`. CI always runs these tests. The proof and native smoke-test job is opt-in on a trusted self-hosted Linux runner labeled `rattle` with the upstream toolchain already provisioned. The VM and library have been independently built with proofs enabled against stock Rattle commit `3237c14`, and all proof checks and smoke tests passed. A green assembler job is **not** a formal-verification badge.

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution standards and [SECURITY.md](SECURITY.md) for the threat model and responsible disclosure.

## License

[MIT](LICENSE). The separately installed upstream Rattle and AnTT toolchain retains its own license.
