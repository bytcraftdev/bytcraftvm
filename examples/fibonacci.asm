; Compute F(input), with input supplied by the host in memory[0].
; Default example input: 10. F(10) = 55.
PUSH 0
STORE 1
PUSH 1
STORE 2
loop:
    LOAD 0
    JZ done
    LOAD 1
    LOAD 2
    ADD
    LOAD 2
    STORE 1
    STORE 2
    LOAD 0
    PUSH 1
    SUB
    STORE 0
    JMP loop
done:
    LOAD 1
    HALT
