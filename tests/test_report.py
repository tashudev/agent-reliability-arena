import json
import unittest
from pathlib import Path
from arena.report import render

class ReportTests(unittest.TestCase):
    def test_report_preserves_data_and_escapes_script_boundary(self):
        obj=json.loads((Path(__file__).parent.parent/"examples/scripted-control.json").read_text())
        obj["decisions"]["normal"]["raw"]='</script><script>alert(1)</script>'
        report=render([obj])
        self.assertNotIn('</script><script>alert(1)',report)
        self.assertIn('\\u003c/script\\u003e',report)
        self.assertIn('Control results are not LLM scores',report)
    def test_report_reproducible(self):
        root=Path(__file__).parent.parent
        objs=[json.loads((root/"examples"/name).read_text()) for name in ("scripted-control.json","llama32-pilot.json","nemotron-batch-replay.json")]
        self.assertEqual(render(objs),(root/"examples/workbench.html").read_text())
