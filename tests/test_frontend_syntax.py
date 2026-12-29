import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest


class FrontendSyntaxTests(unittest.TestCase):
    def test_inline_site_scripts_parse(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        html_path = pathlib.Path(__file__).resolve().parent.parent / "index.html"
        document = html_path.read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?:\\s[^>]*)?>([\\s\\S]*?)</script>", document, re.IGNORECASE)
        self.assertTrue(scripts, "index.html should contain its application script")
        for index, script in enumerate(scripts):
            with self.subTest(script=index):
                with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tmp:
                    tmp.write(script)
                    script_path = tmp.name
                try:
                    result = subprocess.run(
                        [node, "--check", script_path],
                        capture_output=True, text=True, check=False, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
                finally:
                    pathlib.Path(script_path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
