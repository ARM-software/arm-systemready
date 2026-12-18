#!/usr/bin/env python3
# Copyright (c) 2026, Arm Limited or its affiliates. All rights reserved.
# SPDX-License-Identifier : Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#  http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Exercise the archived-config merger through its public CLI."""

import json
from pathlib import Path
import subprocess
import sys

import pytest


PARSER = Path(__file__).resolve().parents[1] / "log_parser"
PASS = [{"subtests": [{"sub_test_result": "PASSED"}]}]
FAIL = [{"subtests": [{"sub_test_result": "FAILED"}]}]
BASE = dict.fromkeys(("bsa", "fwts", "sct", "os_test"), PASS)
SERVER = {**BASE, "sbsa": PASS, "sbmr_ib": [{"Test_cases": PASS}], "sbmr_oob": [{"Test_cases": PASS}]}
CUSTOM = ("custom_run=true\nserver_run=true\nvirtual_run=true\n"
          "[BSA]\nautomation_bsa_run=true\n[SCT]\nautomation_sct_run=true\n"
          "[FWTS]\nautomation_fwts_run=true\n")
OVERALL = "Overall Compliance Result"


def merge(tmp_path, flags, logs, only=None, mode="SR"):
    config, output = tmp_path / "run.ini", tmp_path / "output.json"
    args = [sys.executable, PARSER / "merge_jsons.py", "--mode", mode]
    if flags is not None:
        config.write_text(f"[AUTOMATION]\n{flags}\n")
        args += ["--run-config", config]
    if only:
        args += ["--selected-suites", only]
    args.append(output)
    for name, rows in logs.items():
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps({"test_results": rows}))
        args.append(path)
    subprocess.run(args, check=True, capture_output=True)
    return json.loads(output.read_text())["Suite_Name: acs_info"]["ACS Results Summary"]


def status(summary, suite, scope="Mandatory"):
    return summary[f"Suite_Name: {scope}  : {suite}_compliance"]


@pytest.mark.parametrize("flags,profile,logs", [
    (None, None, {**BASE, "vbsa": PASS}),
    ("custom_run=false", "default", {**BASE, "vbsa": FAIL}),
    ("virtual_run=true", "virtual", {**BASE, "bsa": FAIL, "vbsa": PASS}),
    ("server_run=true", "server", SERVER),
    (CUSTOM, "custom", BASE),
])
def test_profile_scope(tmp_path, flags, profile, logs):
    summary = merge(tmp_path, flags, logs)
    assert summary.get("Run profile") == profile
    assert summary[OVERALL] == "Compliant"
    if profile == "custom":
        assert not any("OS_TEST" in key for key in summary)
    else:
        assert status(summary, "OS_TEST") == "Compliant"


@pytest.mark.parametrize("flags,suites", [
    (None, ("VBSA",)),
    ("server_run=true", ("SBSA", "SBMR-IB", "SBMR-OOB")),
    ("custom_run=true\n[SBSA]\nautomation_sbsa_run=true", ("SBSA",)),
])
def test_missing_required_suites(tmp_path, flags, suites):
    summary = merge(tmp_path, flags, BASE)
    assert summary[OVERALL].startswith("Not Compliant")
    for suite in suites:
        assert status(summary, suite) == "Not Compliant: not run"


def test_custom_sbmr_ib_without_oob_and_vbsa(tmp_path):
    flags = CUSTOM + "[VBSA]\nautomation_vbsa_run=true\n[SBMR]\nautomation_sbmr_in_band_run=true"
    summary = merge(tmp_path, flags, {**SERVER, "vbsa": FAIL})
    assert status(summary, "VBSA") == "Not Compliant: Failed 1"
    assert status(summary, "SBMR-IB") == "Compliant"
    assert not any("SBMR-OOB" in key for key in summary)
    assert "Suite_Name: SBMR-OOB" not in json.loads((tmp_path / "output.json").read_text())


@pytest.mark.parametrize("rows,verdict", [(PASS, "Compliant"), (FAIL, "Not Compliant"),
                                           ([], "Not Compliant"), ([{"subtests": []}], "Not Compliant"),
                                           (None, "Not Compliant")])
def test_custom_bsa_only(tmp_path, rows, verdict):
    flags = "custom_run=true\nserver_run=true\nvirtual_run=true\n[BSA]\nautomation_bsa_run=true"
    logs = {"os_test": FAIL, "sct": FAIL, "pcie_option_rom_arch_audit": FAIL}
    if rows is not None:
        logs["bsa"] = rows
    summary = merge(tmp_path, flags, logs)
    assert summary[OVERALL].split(" : ")[0] == verdict
    assert [k for k in summary if k.startswith("Suite_Name:")] == ["Suite_Name: Mandatory  : BSA_compliance"]
    assert set(json.loads((tmp_path / "output.json").read_text())) <= {"Suite_Name: acs_info", "Suite_Name: BSA"}


def test_custom_no_assessable_suite(tmp_path):
    """Distinguish selecting nothing from selecting SCRT, which has no suite verdict."""
    assert merge(tmp_path, "custom_run=true", BASE)[OVERALL].startswith("Not run")
    flags = "custom_run=true\n[SCRT]\nautomation_scrt_run=true"
    assert merge(tmp_path, flags, BASE)[OVERALL].startswith("Not assessed")


@pytest.mark.parametrize("logs,expected", [({}, "Not Compliant"), ({"bbsr_sct": FAIL}, "Not Compliant"),
                                           ({"bbsr_sct": PASS}, "Compliant")])
def test_custom_bbsr_selected_only(tmp_path, logs, expected):
    summary = merge(tmp_path, "custom_run=true\n[BBSR_SCT]\nautomation_bbsr_sct_run=true", logs or {"bsa": PASS})
    assert summary[OVERALL].split(" : ")[0] == expected
    assert status(summary, "BBSR-SCT", "Extension")
    assert not any("BBSR-FWTS" in k for k in summary)
    assert not summary["BBSR compliance results"].startswith("Compliant")


@pytest.mark.parametrize("extra,expected", [
    ({}, "Not run"),
    ({"bbsr_sct": PASS}, "Not Compliant"),
    (dict.fromkeys(("bbsr_sct", "bbsr_fwts", "bbsr_tpm"), PASS), "Compliant"),
])
def test_server_bbsr_is_separate(tmp_path, extra, expected):
    summary = merge(tmp_path, "server_run=true", {**SERVER, **extra})
    assert summary[OVERALL] == "Compliant"
    assert summary["BBSR compliance results"].split(" : ")[0] == expected


@pytest.mark.parametrize("result,expected", [
    ("FAILED", "Not Compliant"), ("FAILED (WITH WAIVER)", "Compliant with waivers"),
    ("PASSED", "Compliant"), ("SKIPPED", "Compliant"), ("ABORTED", "Compliant"),
])
def test_filtered_verdict(tmp_path, result, expected):
    logs = {"bsa": [{"subtests": [{"sub_test_result": result}]}], "sct": FAIL}
    summary = merge(tmp_path, CUSTOM, logs, only="BSA")
    assert summary[OVERALL].split(" : ")[0] == expected


@pytest.mark.parametrize("only,extra,expected", [
    ("BSA", {}, "Not run — BSA was not selected for this Virtual run."),
    ("BSA,PCIE-OPTION-ROM-ARCH-AUDIT", {}, "Not run — no test results for the requested suites."),
    ("BSA,VBSA", {}, "Not Compliant"),
    ("BSA,VBSA", {"vbsa": PASS}, "Compliant"),
    ("PCIE-OPTION-ROM-ARCH-AUDIT", {"pcie_option_rom_arch_audit": [{"suite_summary": {}}]}, "Not run"),
    ("PCIE-OPTION-ROM-ARCH-AUDIT", {"pcie_option_rom_arch_audit": [
        {"Test_case": "Audit", "test_result": "PASSED"}]}, "Compliant"),
])
def test_filtered_evidence(tmp_path, only, extra, expected):
    summary = merge(tmp_path, "virtual_run=true", {"bsa": PASS, **extra}, only=only)
    assert summary[OVERALL].startswith(expected)


def test_dt_keeps_vbsa_recommended(tmp_path):
    summary = merge(tmp_path, None, {"vbsa": PASS}, mode="DT")
    assert status(summary, "VBSA", "Recommended") == "Compliant"
    assert "Run profile" not in summary


def test_replay_profile_override(tmp_path):
    out = tmp_path / "acs_summary"
    config = out / "config/acs_run_config.ini"
    config.parent.mkdir(parents=True)
    config.write_text("[AUTOMATION]\ncustom_run=false\n")
    (tmp_path / "uefi").mkdir()
    (tmp_path / "uefi/BsaResults.log").write_text(
        "*** Running PE tests ***\nB_PE_01 : 1 : test\nResult: PASSED\n")
    parser = ["bash", PARSER / "main_log_parser.sh", tmp_path]
    run = subprocess.run(parser, check=True, capture_output=True, text=True)
    assert any("WARNING" in line and "BsaResultsKernel.log" in line for line in run.stdout.splitlines())
    merged = out / "acs_jsons/merged_results.json"
    summary = json.loads(merged.read_text())["Suite_Name: acs_info"]["ACS Results Summary"]
    assert status(summary, "BSA") == "Compliant"

    override = tmp_path / "virtual override.ini"
    override.write_text("[AUTOMATION]\nvirtual_run=true\n")
    for args in (["", "", "", override], []):
        subprocess.run([*parser, *args], check=True, capture_output=True)
        report = json.loads(merged.read_text())
        summary = report["Suite_Name: acs_info"]["ACS Results Summary"]
        assert summary["Run profile"] == "virtual"
        assert status(summary, "VBSA") == "Not Compliant: not run"
        assert (out / "acs_jsons/bsa.json").is_file() and "Suite_Name: BSA" not in report
        html = (out / "html_detailed_summaries/acs_summary.html").read_text()
        assert html.count("Virtual run") == 1


def test_custom_bsa_report_ignores_os_files(tmp_path):
    ini = tmp_path / "run.ini"
    ini.write_text("[AUTOMATION]\ncustom_run=true\n[BSA]\nautomation_bsa_run=true\n")
    archive = tmp_path / "acs_results"
    (archive / "uefi").mkdir(parents=True)
    (archive / "uefi/BsaResults.log").write_text("*** Running PE tests ***\nB_PE_01 : 1 : test\nResult: PASSED\n")
    os_logs = tmp_path / "os-logs/linux-test/systemready-band-compliance-logs"
    os_logs.mkdir(parents=True)
    (os_logs / "ethtool-test.log").write_text("FAIL\n")
    subprocess.run(["bash", PARSER / "main_log_parser.sh", archive, "", "", "", ini],
                   check=True, capture_output=True)
    out = archive / "acs_summary"
    assert not (out / "acs_jsons/os_test.json").exists()
    report = json.loads((out / "acs_jsons/merged_results.json").read_text())
    assert set(report) == {"Suite_Name: acs_info", "Suite_Name: BSA"}
    assert report["Suite_Name: acs_info"]["ACS Results Summary"][OVERALL] == "Compliant"
    page = (out / "html_detailed_summaries/acs_summary.html").read_text()
    assert "SRS requirements compliance results (selected suites only)" in page
    assert "os_tests_detailed.html" not in page


def test_standalone_evidence(tmp_path):
    from jsonschema import Draft202012Validator

    archive = tmp_path / "results"
    config = archive / "acs_summary/config/acs_run_config.ini"
    config.parent.mkdir(parents=True)
    config.write_text("[AUTOMATION]\ncustom_run=true\n[VBSA]\nautomation_vbsa_run=true\n")
    for name, rule in (("uefi/VbsaResults.log", "V_L1PE_02"), ("linux/VbsaResultsKernel.log", "B_MEM_03")):
        path = archive / name
        path.parent.mkdir()
        path.write_text(f"*** Running PE tests ***\n{rule} : 1 : captured rule\nResult: PASSED\n"
                        "---- ACS Summary ----\nTotal Rules Run: 1\nPassed: 1\nPassed (*Partial): 0\n"
                        "Warnings: 0\nSkipped: 0\nFailed: 0\nPAL Not Supported: 0\n"
                        "Test Not Implemented: 0\n---------------------------------\n")
    out = tmp_path / "report"
    subprocess.run(["bash", PARSER / "main_log_parser.sh", "--standalone", "--mode", "SR",
                    "--suite", "VBSA", "--input-log", archive, "--output", out,
                    "--outputs", "json,summary"], check=True, capture_output=True)
    report = json.loads((out / "acs_jsons/merged_results.json").read_text())
    info = report["Suite_Name: acs_info"]
    summary = info["ACS Results Summary"]
    assert summary["Run profile"] == "custom"
    assert status(summary, "VBSA") == summary[OVERALL] == "Compliant"
    rows = report["Suite_Name: VBSA"]["test_results"]
    rules = {case["Test_case"].split()[0] for row in rows for case in row["testcases"]}
    assert rules == {"V_L1PE_02", "B_MEM_03"}

    schema = json.loads((PARSER / "acs-results-schema.json").read_text())
    validator = Draft202012Validator(schema)
    info["System Info"] = dict.fromkeys(schema["definitions"]["system_info"]["properties"], "Unknown")
    info["System Info"]["Band"] = summary["Band"] = "SystemReady band"
    validator.validate(report)
    grade = summary.pop("Suite_Name: Mandatory  : VBSA_compliance")
    assert not validator.is_valid(report)
    summary["Suite_Name: Mandatory  : VBSA_compliance"] = grade
    rows.clear()
    assert not validator.is_valid(report)
