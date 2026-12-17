"""Independent validator report parser must fail closed and preserve real failures."""
import tempfile
import unittest
from pathlib import Path
from scripts.pdfua_validation import summarize

PASS = '''<?xml version="1.0"?>
<report><buildInformation><releaseDetails id="validation-model" version="1.30.4"/></buildInformation>
<jobs><job><validationReport profileName="PDF/UA-1 validation profile" isCompliant="true">
<details passedRules="100" failedRules="0" passedChecks="200" failedChecks="0"/>
</validationReport></job></jobs>
<batchSummary totalJobs="1" failedToParse="0" encrypted="0" outOfMemory="0" veraExceptions="0"/>
</report>'''
FAIL = PASS.replace('isCompliant="true"', 'isCompliant="false"').replace(
    'failedRules="0"', 'failedRules="1"').replace(
    'failedChecks="0"', 'failedChecks="2"').replace(
    '<details passedRules=', '<details passedRules=').replace(
    '</validationReport>', '<rule specification="ISO 14289-1" clause="7.2" testNumber="1" status="failed" failedChecks="2"><description>Missing tag.</description></rule></validationReport>')


class VeraPDFReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.pdf = self.directory / "test.pdf"
        self.pdf.write_bytes(b"%PDF-1.7 fixture")
        self.xml = self.directory / "result.xml"

    def parse(self, content, code=0):
        self.xml.write_text(content)
        return summarize(self.xml, self.pdf, code)

    def test_compliant_is_still_not_certified(self):
        result = self.parse(PASS)
        self.assertTrue(result["machine_checks_passed"])
        self.assertFalse(result["pdf_ua_certified"])
        self.assertFalse(result["human_reading_order_review_passed"])
        self.assertEqual(len(result["document_sha256"]), 64)

    def test_noncompliant_preserves_all_rule_details(self):
        result = self.parse(FAIL, 1)
        self.assertFalse(result["machine_checks_passed"])
        self.assertEqual(result["failed_rules"], 1)
        self.assertEqual(result["rule_failures"][0]["clause"], "7.2")
        self.assertEqual(result["failed_checks"], 2)

    def test_rejects_wrong_flavor(self):
        with self.assertRaisesRegex(ValueError, "Unexpected validation profile"):
            self.parse(PASS.replace("PDF/UA-1", "PDF/A-1b"))

    def test_rejects_infrastructure_error(self):
        with self.assertRaisesRegex(ValueError, "infrastructure"):
            self.parse(PASS, 7)

    def test_rejects_report_exit_disagreement(self):
        with self.assertRaisesRegex(ValueError, "contradicts"):
            self.parse(PASS, 1)

    def test_rejects_no_actual_validation(self):
        with self.assertRaisesRegex(ValueError, "one actual"):
            self.parse("<report><batchSummary totalJobs='0'/></report>")

    def test_rejects_unparseable_xml(self):
        with self.assertRaisesRegex(ValueError, "well-formed"):
            self.parse("<bad")

    def test_rejects_nonconformant_without_rule_details(self):
        with self.assertRaisesRegex(ValueError, "actionable"):
            self.parse(PASS.replace('isCompliant="true"', 'isCompliant="false"'), 1)

    def test_rejects_missing_pdf(self):
        self.xml.write_text(PASS)
        self.pdf.unlink()
        with self.assertRaisesRegex(ValueError, "Missing input PDF"):
            summarize(self.xml, self.pdf, 0)


if __name__ == "__main__":
    unittest.main()
