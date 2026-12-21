# Security policy

bytcraftvm is experimental. Its candidate proof contracts have not yet been accepted by a local Rattle checker. Do not rely on this repository as the sole security boundary for production workloads.

Report suspected isolation violations, metering bypasses and proof soundness issues privately to the repository maintainer (GitHub private vulnerability reporting, if enabled). Include a minimal bytecode reproducer, fuel, input, capability bit, upstream toolchain revision, and observed result. Avoid publishing a working exploit before maintainers can investigate.

The host must set its own fuel and input ceilings, deny EMIT unless needed, bound concurrent runs, impose an external process deadline and isolate the CLI with OS-level controls. Do not supply guest-selected capabilities or secrets. Treat all returned values and emitted words as untrusted data. The CLI waits for EOF and therefore is not a total function; its blocking behavior is outside the VM contract.

Out of scope: hardware faults, side channels, malicious compilers, process limits, OS vulnerabilities, denial of service across many calls, or the semantics of actions the host takes after receiving output.
