from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET
from sentinel import run, DEFAULT, dashboard, junit, validate_config

class SentinelTests(unittest.TestCase):
    def test_clean_release(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/"index.html").write_text('<html lang="en"><title>Home</title><main>Hello</main></html>')
            report=run(root,DEFAULT)
            self.assertEqual(report["new"],0)
            self.assertEqual(report["pages"],1)
            self.assertEqual(ET.fromstring(junit(report)).attrib["failures"],"0")

    def test_budgets_and_baseline_delta(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/"index.html").write_text('<html><title>Home</title>')
            (root/"app.js").write_text("x"*10)
            tiny={**DEFAULT,"max_asset_bytes":5}
            baseline=run(root,tiny)
            self.assertEqual(baseline["new"],2)
            (root/"index.html").write_text('<html lang="en"><title>Home</title><a href="/lost">Lost</a>')
            report=run(root,tiny,baseline)
            self.assertEqual((report["new"],report["resolved"]),(1,1))
            self.assertEqual(ET.fromstring(junit(report)).attrib["failures"],"1")

    def test_dashboard_escapes_untrusted_values(self):
        report={"pages":1,"bytes":1,"new":1,"resolved":0,"findings":[{"path":"<script>","rule":"x","message":"<img>","regression":True}]}
        output=dashboard(report)
        self.assertIn("&lt;script&gt;",output)
        self.assertNotIn("<script>",output)

    def test_budget_validation(self):
        with self.assertRaises(ValueError):
            validate_config({**DEFAULT,"max_asset_bytes":True})

    def test_empty_release(self):
        with TemporaryDirectory() as d:
            self.assertEqual(run(Path(d),DEFAULT)["new"],1)
