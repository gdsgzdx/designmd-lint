import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from designmd_lint import parse_design_md

SCRIPT = Path(__file__).parent / "designmd_lint.py"
EXAMPLES = Path(__file__).parent / "examples"


class DesignMdLintTests(unittest.TestCase):
    def test_yaml_frontmatter_and_nested_colors(self) -> None:
        doc = "---\ncolors:\n  primary: \"#141413\"\n  surface:\n    card: \"#f5f4ed\"\n---\n"
        palette, mode = parse_design_md(doc)
        self.assertEqual(mode, "yaml")
        self.assertEqual(palette["#141413"], ["primary"])
        self.assertEqual(palette["#f5f4ed"], ["surface.card"])

    def test_markdown_table_fallback(self) -> None:
        doc = "# Palette\n| Brand Red | #ff385c |\n| Canvas | #fff |\n"
        palette, mode = parse_design_md(doc)
        self.assertEqual(mode, "markdown")
        self.assertEqual(palette["#ff385c"], ["brand-red"])
        self.assertEqual(palette["#ffffff"], ["canvas"])

    def test_cli_detects_drift_and_respects_ignore(self) -> None:
        res = subprocess.run(
            [sys.executable, str(SCRIPT), str(EXAMPLES / "DESIGN.md"), str(EXAMPLES / "drifted.css"), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        found = [v["found"] for v in data["violations"]]
        self.assertEqual(found, ["#ffffff", "#e5e7eb", "#3b82f6"])

    def test_cli_passes_clean_file_and_ignores_url_fragments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html = Path(tmp) / "index.html"
            html.write_text('<a href="#abc">link</a><div style="color:#141413;background:rgb(250, 249, 245)"></div>')
            res = subprocess.run(
                [sys.executable, str(SCRIPT), str(EXAMPLES / "DESIGN.md"), str(html)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_ansi_color_swatches_flag(self) -> None:
        colored = subprocess.run(
            [sys.executable, str(SCRIPT), str(EXAMPLES / "DESIGN.md"), str(EXAMPLES / "drifted.css"), "--color", "always"],
            capture_output=True,
            text=True,
        )
        self.assertIn("\x1b[48;2;255;255;255m", colored.stdout)
        self.assertIn("\x1b[48;2;250;249;245m", colored.stdout)
        plain = subprocess.run(
            [sys.executable, str(SCRIPT), str(EXAMPLES / "DESIGN.md"), str(EXAMPLES / "drifted.css"), "--color", "never"],
            capture_output=True,
            text=True,
        )
        self.assertNotIn("\x1b[", plain.stdout)


if __name__ == "__main__":
    unittest.main()
