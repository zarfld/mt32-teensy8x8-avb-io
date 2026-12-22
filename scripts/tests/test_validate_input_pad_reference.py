from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from validate_input_pad_reference import validate_layer


class TestMkIVReference(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"layer.gbr"
        # Independent literal raw/selected ordering from Mk IV CuTop.
        rows = [("R9", "/X1+", "/XH1+"), ("R10", "/XH1-", "/X1-"),
                ("R11", "/XH2+", "/X2+"), ("R12", "/XH2-", "/X2-"),
                ("R13", "/XH3+", "/X3+"), ("R14", "/XH3-", "/X3-"),
                ("R15", "/XH4+", "/X4+"), ("R16", "/XH4-", "/X4-")]
        rows += [(f"R{i}", f"/XH{(i+1)//2}{'+' if i%2 else '-'}", "AGND") for i in range(1,9)]
        self.source = "".join(f"%TO.P,{ref},{pin}*%\n%TO.N,{net}*%\nX1Y1D03*\n"
                              for ref, a, b in rows for pin, net in enumerate((a,b),1))
        self.path.write_text(self.source)

    def test_correct(self):
        self.assertEqual(validate_layer(self.path), 32)

    def test_r9_swapped(self):
        self.path.write_text(self.source.replace("%TO.P,R9,1*%\n%TO.N,/X1+*%",
                                                 "%TO.P,R9,1*%\n%TO.N,/XH1+*%"))
        with self.assertRaises(ValueError):
            validate_layer(self.path)

    def test_missing_bleed(self):
        self.path.write_text(self.source.replace("%TO.P,R1,1*%", "%TO.P,R99,1*%"))
        with self.assertRaises(ValueError):
            validate_layer(self.path)


if __name__ == "__main__":
    unittest.main()
