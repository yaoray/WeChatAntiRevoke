import subprocess
import tempfile
import unittest
from pathlib import Path

from wechat_probe.macho import containing_function, find_cstrings, find_literals


class MachOTest(unittest.TestCase):
    def test_finds_revoke_literal_and_vm_address(self):
        fixture = Path(__file__).parent / "fixtures/revoke_fixture.c"
        with tempfile.TemporaryDirectory() as tmp:
            dylib = Path(tmp) / "fixture.dylib"
            subprocess.run(
                [
                    "/usr/bin/clang",
                    "-arch",
                    "arm64",
                    "-dynamiclib",
                    str(fixture),
                    "-o",
                    str(dylib),
                ],
                check=True,
            )
            result = find_cstrings(dylib, ["revokemsg"])
            self.assertEqual(result["architecture"], "arm64")
            self.assertEqual(len(result["matches"]), 1)
            self.assertGreater(result["matches"][0]["vm_address"], 0)
            self.assertIn("revokemsg", result["matches"][0]["text"])

    def test_finds_literal_in_x86_64_slice(self):
        fixture = Path(__file__).parent / "fixtures/revoke_fixture.c"
        with tempfile.TemporaryDirectory() as tmp:
            dylib = Path(tmp) / "fixture-x86.dylib"
            subprocess.run(
                [
                    "/usr/bin/clang",
                    "-arch",
                    "x86_64",
                    "-dynamiclib",
                    str(fixture),
                    "-o",
                    str(dylib),
                ],
                check=True,
            )
            result = find_cstrings(dylib, ["revokemsg"], architecture="x86_64")
            self.assertEqual(result["architecture"], "x86_64")
            self.assertEqual(len(result["matches"]), 1)

    def test_finds_printable_literal_in_any_section(self):
        fixture = Path(__file__).parent / "fixtures/revoke_fixture.c"
        with tempfile.TemporaryDirectory() as tmp:
            dylib = Path(tmp) / "fixture-any-section.dylib"
            subprocess.run(
                [
                    "/usr/bin/clang",
                    "-arch",
                    "x86_64",
                    "-dynamiclib",
                    str(fixture),
                    "-o",
                    str(dylib),
                ],
                check=True,
            )
            result = find_literals(dylib, ["revokemsg"], architecture="x86_64")
            self.assertTrue(result["matches"])
            self.assertIn("section", result["matches"][0])

    def test_finds_function_containing_literal(self):
        fixture = Path(__file__).parent / "fixtures/revoke_fixture.c"
        with tempfile.TemporaryDirectory() as tmp:
            dylib = Path(tmp) / "fixture-function.dylib"
            subprocess.run(
                [
                    "/usr/bin/clang",
                    "-arch",
                    "arm64",
                    "-dynamiclib",
                    str(fixture),
                    "-o",
                    str(dylib),
                ],
                check=True,
            )
            symbols = subprocess.run(
                ["/usr/bin/nm", "-arch", "arm64", "-n", str(dylib)],
                check=True,
                text=True,
                stdout=subprocess.PIPE,
            ).stdout
            symbol_line = next(
                line for line in symbols.splitlines() if line.endswith("_fixture_revoke_message")
            )
            function_address = int(symbol_line.split()[0], 16)
            function = containing_function(dylib, function_address, "arm64")
            self.assertLessEqual(function["start"], function_address)
            self.assertGreater(function["end"], function_address)
            self.assertGreaterEqual(function["index"], 0)
