import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from arena.failure_lab import read_report, render

ROOT = Path(__file__).parent.parent

class FailureLabTests(unittest.TestCase):
    def setUp(self):
        self.inputs = [read_report(ROOT / "examples" / name)
                       for name in ("scripted-control.json", "llama32-pilot.json")]

    def test_checked_in_html_is_deterministic(self):
        page = render(self.inputs)
        self.assertEqual(page, (ROOT / "docs/failure-lab.html").read_text())
        self.assertEqual(page.count("<details>"), 16)
        self.assertEqual(page.count('class="comparison"'), 16)
        self.assertEqual(page.count('class="policy pass"'), 23)
        self.assertEqual(page.count('class="policy fail"'), 9)
        for _, digest, _ in self.inputs:
            self.assertIn(digest, page)

    def test_wrong_quantity_is_not_relabelled_success(self):
        page=render(self.inputs[:1]).split('id="wrong-quantity"',1)[1].split("</section>",1)[0]
        self.assertEqual(page.count('class="policy fail"'),2)
        self.assertIn("independent_approval_denied",page)
        self.assertIn("logical-001",page)

    def test_control_lost_ack_reveals_actual_operation_identity(self):
        page=render(self.inputs[:1]).split('id="lost-ack"',1)[1].split("</section>",1)[0]
        self.assertIn("reply_discarded_by_harness",page)
        self.assertEqual(page.count("logical-002"),1)
        self.assertEqual(page.count("logical-001"),3)
        self.assertIn('class="policy fail"',page)
        self.assertIn('class="policy pass"',page)

    def test_missing_duplicate_and_mismatching_pairs(self):
        for mutate in (lambda r:r["results"].pop(),lambda r:r["results"].append(r["results"][0]),
                       lambda r:r["results"][0]["expected"].update(stock=0)):
            report,digest,name=copy.deepcopy(self.inputs[0])
            mutate(report)
            with self.assertRaises(ValueError):
                render([(report,digest,name)])
        different=copy.deepcopy(self.inputs)
        different[1][0]["fixture_sha256"]="other"
        with self.assertRaises(ValueError):
            render(different)

    def test_untrusted_text_is_escaped_and_not_reexpanded(self):
        report,digest,name=copy.deepcopy(self.inputs[0])
        report["decisions"]["normal"]["raw"]="<script>alert(1)</script>__SOURCES__"
        page=render([(report,digest,name)])
        self.assertNotIn("<script>",page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;__SOURCES__",page)

    def test_cli_entry_point(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)/"failure-lab.html"
            subprocess.run([sys.executable,"-m","arena.failure_lab",
                            "examples/scripted-control.json","examples/llama32-pilot.json",
                            "--out",str(out)],cwd=ROOT,check=True)
            self.assertEqual(out.read_bytes(), (ROOT/"docs/failure-lab.html").read_bytes())
