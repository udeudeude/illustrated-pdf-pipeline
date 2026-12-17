"""Parse an INDEPENDENT veraPDF machine validation report without overstating compliance.

The underlying veraPDF command is run separately in a pinned container.  The
raw XML is kept alongside this JSON, even when the document is non-conforming.
PDF/UA requires human assessment as well as machine checks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _children(node, name):
    return [element for element in node.iter() if _local(element.tag) == name]


def summarize(xml_path, pdf_path, exit_code, flavor="PDF/UA-1"):
    """Fail closed if the validator did not actually validate the expected PDF."""
    xml_path, pdf_path = Path(xml_path), Path(pdf_path)
    if not pdf_path.is_file():
        raise ValueError("Missing input PDF: no conformance result is possible")
    if not xml_path.is_file() or not xml_path.stat().st_size:
        raise ValueError("Missing veraPDF XML: validator did not produce evidence")
    if exit_code not in (0, 1):
        raise ValueError(f"veraPDF infrastructure/parse error (exit code {exit_code})")
    try:
        root = ET.parse(xml_path).getroot()
    except ET.ParseError as exc:
        raise ValueError("veraPDF did not return well-formed XML") from exc
    reports = _children(root, "validationReport")
    summaries = _children(root, "batchSummary")
    if len(reports) != 1 or len(summaries) != 1:
        raise ValueError("Expected one actual veraPDF validation job, not an empty or ambiguous report")
    report, batch = reports[0], summaries[0]
    profile = report.attrib.get("profileName", "")
    if flavor.casefold() not in profile.casefold():
        raise ValueError(f"Unexpected validation profile {profile!r}, expected {flavor}")
    if batch.attrib.get("totalJobs") != "1":
        raise ValueError("Report did not validate exactly one document")
    for attr in ("failedToParse", "encrypted", "outOfMemory", "veraExceptions"):
        if batch.attrib.get(attr) not in ("0", None):
            raise ValueError(f"Validator infrastructure failed: {attr}={batch.attrib[attr]}")
    compliant = report.attrib.get("isCompliant")
    if compliant not in ("true", "false"):
        raise ValueError("Missing machine-readable veraPDF conformance decision")
    if (exit_code == 0) != (compliant == "true"):
        raise ValueError("Validator process exit status contradicts XML compliance")
    details = _children(report, "details")
    info = details[0].attrib if details else {}
    failures = []
    for rule in _children(report, "rule"):
        if rule.attrib.get("status") != "failed":
            continue
        descriptions = _children(rule, "description")
        failures.append({
            "specification": rule.attrib.get("specification"),
            "clause": rule.attrib.get("clause"),
            "test_number": rule.attrib.get("testNumber"),
            "failed_checks": int(rule.attrib.get("failedChecks", "0")),
            "description": " ".join(" ".join(descriptions[0].itertext()).split()) if descriptions else "",
        })
    if compliant == "true" and failures:
        raise ValueError("Conforming report contradicts failed rules")
    if compliant == "false" and not failures:
        raise ValueError("Nonconforming report has no actionable rule failures")
    versions = [{"component": item.attrib.get("id"), "version": item.attrib.get("version")}
                for item in _children(root, "releaseDetails")]
    return {
        "document": pdf_path.name,
        "document_sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
        "validator": "veraPDF",
        "versions": versions,
        "profile": profile,
        "machine_checks_passed": compliant == "true",
        "failed_rules": len(failures),
        "failed_checks": int(info.get("failedChecks", "0")),
        "rule_failures": failures,
        "raw_report": xml_path.name,
        "pdf_ua_certified": False,
        "human_reading_order_review_passed": False,
        "status": "machine_checks_passed_human_review_pending"
                  if compliant == "true" else "machine_nonconformant",
        "caveat": "Machine validation alone cannot certify assistive reading order or PDF/UA.",
    }


def main():
    parser = argparse.ArgumentParser(description="Summarize a real veraPDF validation run")
    parser.add_argument("--xml", required=True)
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--fail-on-noncompliance", action="store_true")
    args = parser.parse_args()
    result = summarize(args.xml, args.pdf, args.exit_code)
    Path(args.output).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PDF/UA machine audit: {result['status']}; {result['failed_rules']} failing rules")
    if args.fail_on_noncompliance and not result["machine_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
