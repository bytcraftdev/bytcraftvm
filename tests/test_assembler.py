import re
import struct
import unittest
from pathlib import Path
from tools.assemble import OPCODES, assemble, packet
from tests.smoke import cases

ROOT = Path(__file__).resolve().parents[1]


class AssemblerTests(unittest.TestCase):
    def test_all_opcodes(self):
        source = "PUSH 255\nPOP\nDUP\nLOAD 63\nSTORE 63\nADD\nSUB\nMUL\nDIV\nJMP 0\nJZ 0\nHALT\nEQ\nLT\nEMIT"
        code = assemble(source)
        self.assertEqual(list(code[::2]), list(range(15)))
        self.assertEqual(list(code[1::2]), [255, 0, 0, 63, 63] + [0]*10)

    def test_labels(self):
        self.assertEqual(assemble("JMP end\nstart: PUSH 7\nJZ start\nend: HALT"),
                         bytes([9, 3, 0, 7, 10, 1, 11, 0]))

    def test_limits(self):
        self.assertEqual(len(assemble("HALT\n"*256)), 512)
        for source in ["", "HALT\n"*257, "PUSH -1", "PUSH 256", "MUL 2", "JMP 1",
                       "JZ missing", "A: HALT\nA: HALT", "BRK", "JMP end\nend:"]:
            with self.subTest(source=source[:40]), self.assertRaises(ValueError):
                assemble(source)

    def test_header(self):
        self.assertEqual(packet(bytes([11, 0]), 5, 7, True),
                         struct.pack("<IIB", 5, 7, 1) + bytes([11, 0]))
        for fuel, word in [(-1, 0), (2**32, 0), (0, 2**32)]:
            with self.assertRaises(ValueError):
                packet(b"", fuel, word)

    def test_opcode_table_matches_rattle(self):
        source = (ROOT / "src/types.rt").read_text()
        constants = {name: int(value) for name, value in re.findall(
            r"pub const ([A-Z]+): u8 = (\d+);", source)}
        self.assertEqual(constants, OPCODES)

    def test_native_smoke_vectors_are_well_formed(self):
        names = set()
        for name, request, status, steps, fuel, value, output in cases():
            self.assertNotIn(name, names)
            names.add(name)
            self.assertEqual(struct.unpack("<I", request[:4])[0], fuel)
            self.assertEqual((len(request) - 9) % 2, 0)
            self.assertLessEqual(len(request), 521)
            self.assertLessEqual(steps, fuel)
            self.assertLessEqual(len(output), 32)
        self.assertGreaterEqual(len(names), 35)

    def test_examples(self):
        for path in (ROOT / "examples").glob("*.asm"):
            with self.subTest(path=path.name):
                self.assertLessEqual(len(assemble(path.read_text())), 512)


if __name__ == "__main__":
    unittest.main()
