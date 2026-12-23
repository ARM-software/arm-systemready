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

import json
from collections import OrderedDict
import argparse
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from suite_registry import (
    normalize_suite_name as registry_normalize_suite_name,
    requirement_table,
    selected_requirement_keys,
)
from run_profile import SUITE_OPTIONS, read_run_profile

# Define color codes
RED = "\033[91m"
YELLOW = "\033[93m"
GREEN = "\033[32m"
RESET = "\033[0m"

# Requirement map for each suite
_REQUIREMENT_MAP = {}
_SELECTED_SUITE_FILTER = None

################################################################################
# 1. Determine if we're in Device Tree (DT) mode or SR mode.
#    main_log_parser.sh passes this explicitly. The flag check remains only for
#    direct legacy invocations of this helper.
################################################################################
YOCTO_FLAG_PATH = "/mnt/yocto_image.flag"
if os.path.isfile(YOCTO_FLAG_PATH):
    DT_OR_SR_MODE = "DT"
else:
    DT_OR_SR_MODE = "SR"


def get_report_suite_prefix():
    """Return the externally visible specification prefix for the active mode."""
    return "EBBR" if DT_OR_SR_MODE == "DT" else "SBBR"


_BAND_COMPLIANCE_SUITES = ("FWTS", "SCT")
_BAND_COMPLIANCE_PREFIXES = ("", "BBR-", "EBBR-", "SBBR-")


def get_report_suite_name(suite_name: str) -> str:
    """Return the band-aware display name while retaining canonical internals."""
    if suite_name in _BAND_COMPLIANCE_SUITES:
        return f"{get_report_suite_prefix()}-{suite_name}"
    return suite_name


################################################################################
# 2. Define Mandatory Suites based on your table
#    (Recommended suites are simply "not in this list"; they won't affect compliance.)
################################################################################

# BBSR is extension
# BSA, Kselftest, PSCI, post script are recommendation

# DT SRS scope table
DT_SRS_SCOPE_TABLE = requirement_table("DT")

# SBSA is mandatory for servers only, default treat as recommended
# if SBSA is run, treat as mandatory
# BBSR is extension

# SR SRS scope table
SR_SRS_SCOPE_TABLE = requirement_table("SR")

def compliance_label(suite_name: str) -> str:
    req = _REQUIREMENT_MAP.get(suite_name, "R")
    if req == "M":
        tag = "Mandatory"
    elif req == "CM":
        tag = "Conditional-Mandatory"
    elif req == "EM":
        tag = "Extension"
    else:
        tag = "Recommended"
    label_suite_name = get_report_suite_name(suite_name)
    # Match the console ordering: “Suite: <tag>  : <suite> …”
    return f"Suite_Name: {tag}  : {label_suite_name}_compliance"


def clear_band_compliance_labels(acs_results_summary):
    """Remove stale FWTS/SCT labels before rebuilding the active-band summary."""
    suffixes = tuple(
        f"  : {prefix}{suite_name}_compliance"
        for prefix in _BAND_COMPLIANCE_PREFIXES
        for suite_name in _BAND_COMPLIANCE_SUITES
    )
    for key in list(acs_results_summary):
        if key.startswith("Suite_Name: ") and key.endswith(suffixes):
            del acs_results_summary[key]

def normalize_suite_name(suite_name: str) -> str:
    return registry_normalize_suite_name(suite_name) or suite_name

def build_selected_suite_filter(selected_suites):
    selected = set(selected_requirement_keys(selected_suites))
    return selected or None


def suite_matches_selected_filter(suite_name):
    if _SELECTED_SUITE_FILTER is None:
        return True
    if suite_name in _SELECTED_SUITE_FILTER:
        return True
    return "OS_TEST" in _SELECTED_SUITE_FILTER and suite_name.startswith("OS_")


def reformat_json(json_file_path):
    """
    Re-format (pretty-print) the file to confirm it's valid JSON.
    """
    try:
        with open(json_file_path, 'r') as jf:
            data = json.load(jf)
        with open(json_file_path, 'w') as jf:
            json.dump(data, jf, indent=4)
    except FileNotFoundError:
        raise
    except json.JSONDecodeError:
        print(f"Warning: {json_file_path} is invalid JSON. Skipping.")

def is_recommended_test_case(suite_entry):
    srs_scope = str(suite_entry.get("SRS scope", "")).strip().lower()
    return srs_scope == "recommended"

def count_fails_in_json(data, skip_recommended=False, suite_key=None):
    """
    Inspect JSON data and count how many tests are 'FAILED' vs 'FAILED_WITH_WAIVER'.
    Returns (failed, failed_with_waiver).
    Recommended entries are excluded only when requested for SR OS compliance.

    Expects a structure with top-level 'test_results' => [ {subtests: [...]} ]
    or a top-level list for subtests. If not recognized, returns (0,0).

    """
    total_failed = 0
    total_failed_with_waiver = 0

    if isinstance(data, dict) and "test_results" in data:
        test_results = data["test_results"]
    elif isinstance(data, list):
        test_results = data
    else:
        return (0, 0)  # no recognized substructure

    if not isinstance(test_results, list):
        return (0, 0)

    for suite_entry in test_results:
        if suite_key == "PCIE_OPTION_ROM_ARCH_AUDIT":
            overall_result = str(suite_entry.get("test_result", "")).upper()
            if "FAIL" in overall_result:
                if "WITH WAIVER" in overall_result:
                    total_failed_with_waiver += 1
                else:
                    total_failed += 1
            continue
        if skip_recommended and is_recommended_test_case(suite_entry):
            continue
        # If testcases exist, count only testcase-level results to avoid double counting.
        testcases = suite_entry.get("testcases", [])
        if testcases:
            for testcase in testcases:
                test_result = testcase.get("Test_result", "")
                if isinstance(test_result, str):
                    if "FAILED" in test_result.upper() or "FAILURE" in test_result.upper() or "FAIL" in test_result.upper():
                        if "(WITH WAIVER)" in test_result.upper():
                            total_failed_with_waiver += 1
                        else:
                            total_failed += 1
        else:
            # Standard structure: subtests at suite level
            subtests = suite_entry.get("subtests", [])
            for sub in subtests:
                res = sub.get("sub_test_result")
                if isinstance(res, dict):
                    # e.g. { "FAILED": 1, "FAILED_WITH_WAIVER": 1, ... }
                    f = res.get("FAILED", 0)
                    fw = res.get("FAILED_WITH_WAIVER", 0)
                    total_failed += f
                    total_failed_with_waiver += fw
                elif isinstance(res, str):
                    # e.g. "FAILED (WITH WAIVER)"
                    if "FAILED" in res.upper() or "FAILURE" in res.upper() or "FAIL" in res.upper():
                        if "(WITH WAIVER)" in res.upper():
                            total_failed_with_waiver += 1
                        else:
                            total_failed += 1
        # SBMR nested structure
        for case in suite_entry.get("Test_cases", []):
            for sub in case.get("subtests", []):
                res = sub.get("sub_test_result")
                if isinstance(res, dict):
                    f = res.get("FAILED", 0)
                    fw = res.get("FAILED_WITH_WAIVER", 0)
                    total_failed += f
                    total_failed_with_waiver += fw
                elif isinstance(res, str):
                    if "FAILED" in res.upper() or "FAILURE" in res.upper() or "FAIL" in res.upper():
                        if "(WITH WAIVER)" in res.upper():
                            total_failed_with_waiver += 1
                        else:
                            total_failed += 1

    return (total_failed, total_failed_with_waiver)

def _get_suite_summary(d):
    if isinstance(d, dict):
        return d.get("suite_summary") or {}
    return {}

def _sum_suite_summary(a, b):
    keys = [
        "total_passed","total_failed","total_failed_with_waiver",
        "total_aborted","total_skipped","total_warnings","total_ignored"
    ]
    sa = _get_suite_summary(a); sb = _get_suite_summary(b)
    return {k: int(sa.get(k, 0)) + int(sb.get(k, 0)) for k in keys}

def load_test_category_data(mode, test_category_path=None):
    """
    Load test category metadata for the selected mode, so merged JSON entries can
    be enriched with waivable, SRS scope, and readiness grouping fields.
    """
    if not test_category_path:
        if mode == "DT":
            test_category_path = BASE_DIR / "test_categoryDT.json"
        else:
            test_category_path = BASE_DIR / "test_category.json"

    try:
        with open(test_category_path, "r") as catf:
            return json.load(catf)
    except Exception:
        return {}

def build_testcategory_dict(category_data):
    """
    Build a helper dictionary:
      result[suite_name_lower][test_suite_name_lower] -> row dictionary
    so we can easily retrieve waivable / scope / readiness grouping etc.
    """
    result = {}
    if not isinstance(category_data, dict):
        return result

    for cat_id, rows in category_data.items():
        if isinstance(rows, list):
            for row in rows:
                suite_str = row.get("Suite", "").strip()
                testsuite_str = row.get("Test Suite", "").strip()
                if not suite_str or not testsuite_str:
                    continue
                # Convert to lowercase for easy matching
                s_lower = suite_str.lower()
                ts_lower = testsuite_str.lower()
                if s_lower not in result:
                    result[s_lower] = {}
                result[s_lower][ts_lower] = row
    return result

test_category_data = load_test_category_data(DT_OR_SR_MODE)
test_cat_dict = build_testcategory_dict(test_category_data)


def set_run_mode(mode, test_category_path=None):
    global DT_OR_SR_MODE, test_category_data, test_cat_dict

    DT_OR_SR_MODE = mode
    test_category_data = load_test_category_data(DT_OR_SR_MODE, test_category_path)
    test_cat_dict = build_testcategory_dict(test_category_data)

def recursive_sort(obj):
    if isinstance(obj, dict):
        # Maintain priority: "Test_suite" first, "Sub_test_suite" second, "subtests" last
        priority_first = ["Test_suite", "Test_sub_suite"]
        priority_last = ["subtests"]

        def sort_key(k):
            k_lower = k.lower()
            if k in priority_first:
                # Force these to the top, in defined order
                return (0, priority_first.index(k))
            elif k in priority_last:
                # Force these to the end
                return (2, 0)
            else:
                # Everything else goes in the middle alphabetically
                return (1, k_lower)

        return OrderedDict(
            (k, recursive_sort(v))
            for k, v in sorted(obj.items(), key=lambda kv: sort_key(kv[0]))
        )

    elif isinstance(obj, list):
        return [recursive_sort(v) for v in obj]
    else:
        return obj

def merge_json_files(json_files, output_file, profile=None):
    merged_results = {}
    suite_fail_data = {}
    has_filtered_evidence = False

    # We'll store the "acs_info" data in acs_info_data (if found)
    acs_info_path = None
    new_json_files = []
    for fpath in json_files:
        if "acs_info.json" in os.path.basename(fpath).lower():
            acs_info_path = fpath
        else:
            new_json_files.append(fpath)

    acs_info_data = None
    acs_results_summary = None

    if acs_info_path and os.path.isfile(acs_info_path):
        try:
            reformat_json(acs_info_path)
            with open(acs_info_path, 'r') as f:
                acs_info_data = json.load(f)
            merged_results["Suite_Name: acs_info"] = acs_info_data

            if isinstance(acs_info_data, dict):
                acs_results_summary = acs_info_data.get("ACS Results Summary")
                if not isinstance(acs_results_summary, dict):
                    acs_results_summary = {}
                    acs_info_data["ACS Results Summary"] = acs_results_summary
        except Exception as e:
            print(f"Warning: Could not load acs_info.json: {e}")

    if not acs_results_summary:
        acs_results_summary = {}
        merged_results["Suite_Name: acs_info"] = {
            "ACS Results Summary": acs_results_summary
        }

    os_logs_found = 0
    # Step 2) Process each suite JSON
    for json_path in new_json_files:
        if not os.path.isfile(json_path):
            print(f"Warning: {json_path} not found. Skipping.")
            continue

        try:
            reformat_json(json_path)
        except json.JSONDecodeError:
            continue

        try:
            with open(json_path, 'r') as jf:
                data = json.load(jf)
        except (FileNotFoundError, json.JSONDecodeError):
            print(f"Warning: {json_path} is invalid JSON. Skipping.")
            continue

        # Identify suite name from filename
        fn = os.path.basename(json_path).upper()
        base_lower = os.path.basename(json_path).lower()
        if "VBSA" in fn:
            section_name = "Suite_Name: VBSA"
            suite_key    = "VBSA"
        elif "BSA" in fn and "SBSA" not in fn:
            section_name = "Suite_Name: BSA"
            suite_key    = "BSA"
        elif "SBSA" in fn:
            section_name = "Suite_Name: SBSA"
            suite_key    = "SBSA"
        elif "BBSR" in fn and "FWTS" in fn:
            section_name = "Suite_Name: BBSR-FWTS"
            suite_key    = "BBSR-FWTS"
        elif "FWTS" in fn:
            section_name = f"Suite_Name: {get_report_suite_prefix()}-FWTS"
            suite_key    = "FWTS"
        elif "BBSR" in fn and "SCT" in fn:
            section_name = "Suite_Name: BBSR-SCT"
            suite_key    = "BBSR-SCT"
        elif "BBSR" in fn and "TPM" in fn:
            section_name = "Suite_Name: BBSR-TPM"
            suite_key    = "BBSR-TPM"
        elif "SCT" in fn:
            section_name = f"Suite_Name: {get_report_suite_prefix()}-SCT"
            suite_key    = "SCT"
        elif "SBMR_IB" in fn or "SBMR-IB" in fn or "sbmr_ib" in base_lower:
            section_name = "Suite_Name: SBMR-IB"
            suite_key    = "SBMR-IB"
        elif "SBMR_OOB" in fn or "SBMR-OOB" in fn or "sbmr_oob" in base_lower:
            section_name = "Suite_Name: SBMR-OOB"
            suite_key    = "SBMR-OOB"
        elif "CAPSULE_UPDATE" in fn:
            section_name = "Suite_Name: CAPSULE_UPDATE"
            suite_key    = "Capsule Update"
        elif "DT_KSELFTEST" in fn:
            section_name = "Suite_Name: DT Kselftest"
            suite_key    = "DT_KSELFTEST"
        elif "DT_VALIDATE" in fn:
            section_name = "Suite_Name: DT Validate"
            suite_key    = "DT_VALIDATE"
        elif os.path.basename(json_path).lower() == "ethtool_test.json":
            section_name = "Suite_Name: Ethtool Test"
            suite_key    = "ETHTOOL_TEST"
        elif os.path.basename(json_path).lower() == "os_test.json":
            section_name = "Suite_Name: OS Tests"
            suite_key    = "OS_TEST"
            _REQUIREMENT_MAP["OS_TEST"] = "M"
        elif "ethtool_test" in fn.lower():
            base_name_no_ext = os.path.splitext(os.path.basename(json_path))[0]
            section_name = f"Suite_Name: OS Tests - {base_name_no_ext}"
            suite_key    = f"OS_{base_name_no_ext}"
            global DT_SRS_SCOPE_TABLE
            DT_SRS_SCOPE_TABLE += [(f"OS_{base_name_no_ext}","M")]
            _REQUIREMENT_MAP[f"OS_{base_name_no_ext}"] = "M"
            os_logs_found += 1
            if os_logs_found == 3:
                DT_SRS_SCOPE_TABLE.remove(("OS_TEST","M"))
        elif "READ_WRITE_CHECK_BLK_DEVICES" in fn:
            section_name = "Suite_Name: Read Write Check Block Devices"
            suite_key    = "READ_WRITE_CHECK_BLK_DEVICES"
        elif "spin_table_check" in fn.lower():
            section_name = "Suite_Name: EBBR Spin-table Usage Validation"
            suite_key    = "SPIN_TABLE_CHECK"
        elif "NETWORK_BOOT" in fn or "network_boot" in fn.lower():
            section_name = "Suite_Name: Network boot"
            suite_key    = "NETWORK_BOOT"
        elif "reserved_memory_map" in fn.lower():
            section_name = "Suite_Name: Reserved Memory Map"
            suite_key    = "RESERVED_MEMORY_MAP"
        elif "dtb_alignment" in fn.lower():
            section_name = "Suite_Name: DTB Alignment"
            suite_key    = "DTB_ALIGNMENT"
        elif "SMBIOS" in fn:
            section_name = "Suite_Name: SMBIOS"
            suite_key    = "SMBIOS"
        elif "PSCI" in fn:
            section_name = "Suite_Name: PSCI"
            suite_key    = "PSCI"
        elif "PCIE_OPTION_ROM_ARCH_AUDIT" in fn:
            section_name = "Suite_Name: PcieOptionRomArchAudit"
            suite_key    = "PCIE_OPTION_ROM_ARCH_AUDIT"
        elif "PFDI" in fn:
            section_name = "Suite_Name: PFDI"
            suite_key    = "PFDI"
        elif "SCMI" in fn:
            section_name = "Suite_Name: SCMI"
            suite_key    = "SCMI"
        elif "runtime_dev_map" in fn.lower():
            section_name = "Suite_Name: Runtime device mapping"
            suite_key    = "RUNTIME_DEV_MAP"
        elif "POST_SCRIPT" in fn:
            section_name = "Suite_Name: POST_SCRIPT"
            suite_key    = "POST_SCRIPT"
        elif fn == "FFA.JSON":
            if DT_OR_SR_MODE != "DT":
                continue
            section_name = "Suite_Name: FF-A"
            suite_key    = "FFA"
        else:
            section_name = "Suite_Name: Unknown"
            suite_key    = "Unknown"

        if profile and not profile.includes_result(suite_key):
            continue

        # If 'data' is a dict with 'test_results' list, unify it
        if (isinstance(data, dict)
            and "test_results" in data
            and isinstance(data["test_results"], list)
        ):
            data_list = data["test_results"]
        else:
            data_list = data

        if profile and profile.custom and not (isinstance(data_list, list) and any(
            isinstance(row, dict) and (row.get("testcases") or row.get("subtests") or
                any(case.get("subtests") for case in row.get("Test_cases", []) if isinstance(case, dict)))
            for row in data_list
        )):
            continue  # An empty selected suite is missing evidence, not a pass.


        ########################################################################
        # Enrich each test_suite dict with matching fields from test_cat_dict
        ########################################################################
        # suite_key is e.g. "BSA", so we'll look up suite_key.lower() in test_cat_dict
        # data might be a list of test_suite dicts (like BSA suite).
        # If there's a match on "Test_suite" => "Test Suite", copy fields.
        # Determine lookup suite key for Standalone-style sub-suites
        lookup_suite_key = suite_key.lower()
        standalone_aliases = {
            "dt_kselftest", "dt_validate", "ethtool_test",
            "read_write_check_blk_devices", "spin_table_check",
            "psci", "capsule update", "network_boot", "smbios",
            "runtime_dev_map", "reserved_memory_map", "dtb_alignment",
            "pcie_option_rom_arch_audit", "ffa"
        }
        if lookup_suite_key in standalone_aliases or lookup_suite_key.startswith("os_"):
            lookup_suite_key = "standalone"
        if (profile and _SELECTED_SUITE_FILTER and suite_matches_selected_filter(suite_key)
                and isinstance(data_list, list) and data_list):
            # An empty suite or a Standalone totals row is not a test result.
            if suite_key.lower() not in standalone_aliases or any(
                isinstance(row, dict) and "Test_case" in row for row in data_list
            ):
                has_filtered_evidence = True
        # The TPM event-log report is represented by the Measured boot log row
        # under BBSR-Standalone in test_categoryDT.json.
        if lookup_suite_key == "bbsr-tpm":
            lookup_suite_key = "bbsr-standalone"
        if lookup_suite_key in ("sbmr-ib", "sbmr-oob"):
            lookup_suite_key = "sbmr"
        if lookup_suite_key in test_cat_dict:
            # Now use 'data_list' instead of 'data'
            if isinstance(data_list, list):
                for ts_dict in data_list:
                    if not isinstance(ts_dict, dict):
                        continue

                    ts_name_merged = (
                        ts_dict.get("Test_suite")
                        or ts_dict.get("Test_suite_name")
                        or ""
                    ).strip().lower()
                    if suite_key.lower() == "bbsr-tpm" and ts_name_merged == "bbsr-tpm":
                        ts_name_merged = "measured boot log"
                    if ts_name_merged in test_cat_dict[lookup_suite_key]:
                        row_vals = test_cat_dict[lookup_suite_key][ts_name_merged]
                        if "Waivable" in row_vals:
                            ts_dict["Waivable"] = row_vals["Waivable"]
                        if "SRS scope" in row_vals:
                            ts_dict["SRS scope"] = row_vals["SRS scope"]
                        if "Description" in row_vals:
                            ts_dict["Test_suite_info"] = row_vals["Description"]
                        if "Main Readiness Grouping" in row_vals:
                            ts_dict["Main Readiness Grouping"] = row_vals["Main Readiness Grouping"]

                        desired_order = [
                            "Test_suite",
                            "Test_suite_name",
                            "Test_suite_description",
                            "Test_suite_info",
                            "Waivable",
                            "SRS scope",
                            "Main Readiness Grouping",
                            "Sub_test_suite",
                            "Test_case",
                            "Test_case_description",
                            "Test Entry Point GUID",
                            "Returned Status Code",
                            "test_result",
                            "reason",
                            "subtests",
                            "test_case_summary"
                        ]
                        temp = {}
                        for key in desired_order:
                            if key in ts_dict:
                                temp[key] = ts_dict[key]
                        for key, val in ts_dict.items():
                            if key not in temp:
                                temp[key] = val
                        ts_dict.clear()
                        ts_dict.update(temp)
        merged_results[section_name] = data

        f, fw = count_fails_in_json(
            data, skip_recommended=(DT_OR_SR_MODE == "SR" and suite_key == "OS_TEST"),
            suite_key=suite_key,
        )
        if suite_key in suite_fail_data:
            suite_fail_data[suite_key]["Failed"] += f
            suite_fail_data[suite_key]["Failed_with_Waiver"] += fw
        else:
            suite_fail_data[suite_key] = {
                "Failed": f,
                "Failed_with_Waiver": fw
            }
    # --- ensure labels use the right Mandatory/Recommended tags for this mode ---
    base_table = DT_SRS_SCOPE_TABLE if DT_OR_SR_MODE == "DT" else SR_SRS_SCOPE_TABLE
    custom = profile is not None and profile.custom
    if custom:
        base_table = [(n, "EM" if r == "EM" else "M") for n, r in base_table if n in profile.suites]
    elif profile:
        # A virtual preset uses vBSA instead of BSA; custom adds vBSA only if selected.
        base_table = [(n, r) for n, r in base_table
                      if not (n == "BSA" and profile.profile == "virtual")
                      and not (n == "VBSA" and n not in profile.suites)]
    if _SELECTED_SUITE_FILTER is not None:
        base_table = [(n, r) for (n, r) in base_table if suite_matches_selected_filter(n)]

    for n, r in base_table:
        _REQUIREMENT_MAP.setdefault(n, r)

    # Step 3) Compute *per-suite* and overall compliance
    # Base mandatory set
    mandatory_suites = set(base_table)
    if DT_OR_SR_MODE == "SR" and not custom:
        # A known selection also makes a missing server suite mandatory.
        # Archives without a profile retain the original log-based promotion.
        server_suites = set(profile.suites) if profile else set(suite_fail_data)
        promote = {"SBSA"} if "SBSA" in server_suites else set()
        if {"SBMR-IB", "SBMR-OOB"} & server_suites:
            promote.update({"SBMR-IB", "SBMR-OOB"})
        for n in promote:
            _REQUIREMENT_MAP[n] = "M"
        mandatory_suites = {(n, "M") if n in promote else (n, r) for (n, r) in mandatory_suites}

    overall_comp = "Compliant"
    # Keep track of missing_suites and non_waived_suites for parentheses
    # Separate tracking for mandatory and recommended
    mandatory_missing_list = []
    mandatory_non_waived_list = []
    recommended_missing_list = []
    recommended_non_waived_list = []

    if profile:
        acs_results_summary["Run profile"] = profile.profile
    elif acs_info_data and isinstance(acs_info_data, dict):
        acs_results_summary = acs_info_data.get("ACS Results Summary", {})
    else:
        acs_results_summary = merged_results["Suite_Name: acs_info"].get("ACS Results Summary", {})

    if DT_OR_SR_MODE == "DT":
        acs_results_summary.pop("Run profile", None)
    clear_band_compliance_labels(acs_results_summary)

    for suite_name, requirement in mandatory_suites:
        if custom:
            # Keep BBSR's Extension label, but require every selected suite for this run.
            requirement = "M"
        report_suite_name = get_report_suite_name(suite_name)
        if suite_name not in suite_fail_data:
            label = compliance_label(suite_name)
            if requirement == "M":
                acs_results_summary[label] = "Not Compliant: not run"
                print(f"{RED}Suite: Mandatory  : {report_suite_name}: {acs_results_summary[label]}{RESET}")
                overall_comp = "Not Compliant"
                mandatory_missing_list.append(report_suite_name)
            elif requirement == "CM":
                acs_results_summary[label] = "Not Run"
                print(f"Suite: Conditional-Mandatory  : {report_suite_name}: {acs_results_summary[label]}")
                #overall_comp = "Not Compliant"
                #mandatory_missing_list.append(suite_name)
            elif requirement == "EM":
                acs_results_summary[label] = "Not Run"
                print(f"Suite: Extension  : {report_suite_name}: {acs_results_summary[label]}")
            else:
                if DT_OR_SR_MODE == "DT":
                    acs_results_summary[label] = "Not Compliant: not run"
                    print(f"{RED}Suite: Recommended: {report_suite_name}: {acs_results_summary[label]}{RESET}")
                    overall_comp = "Not Compliant"
                    recommended_missing_list.append(report_suite_name)
                else:
                    acs_results_summary[label] = "Not Run"
                    print(f"Suite: Recommended: {report_suite_name}: {acs_results_summary[label]}")
                    recommended_missing_list.append(report_suite_name)
        else:
            fail_info = suite_fail_data.get(suite_name)
            f = fail_info.get("Failed", 0)
            fw = fail_info.get("Failed_with_Waiver", 0)
            label = compliance_label(suite_name)
            if (f + fw) == 0:
                acs_results_summary[label] = "Compliant"
                if requirement in ("M", "CM"):
                    if requirement == "M":
                        print(f"Suite: Mandatory  : {report_suite_name}: {acs_results_summary[label]}")
                    else:
                        print(f"Suite: Conditional-Mandatory  : {report_suite_name}: {acs_results_summary[label]}")
                elif requirement == "EM":
                    print(f"Suite: Extension  : {report_suite_name}: {acs_results_summary[label]}")
                else:
                    print(f"Suite: Recommended: {report_suite_name}: {acs_results_summary[label]}")
            elif f == 0 and fw > 0:
                acs_results_summary[label] = f"Compliant with waivers: Waivers {fw}"
                if requirement in ("M", "CM"):
                    if requirement == "M":
                        print(f"Suite: Mandatory  : {report_suite_name}: {acs_results_summary[label]}")
                    else:
                         print(f"Suite: Conditional-Mandatory  : {report_suite_name}: {acs_results_summary[label]}")
                elif requirement == "EM":
                    print(f"Suite: Extension  : {report_suite_name}: {acs_results_summary[label]}")
                else:
                    print(f"Suite: Recommended: {report_suite_name}: {acs_results_summary[label]}")
                if requirement in ("M", "CM") and overall_comp != "Not Compliant":
                    overall_comp="Compliant with waivers"
            else:
                acs_results_summary[label] = f"Not Compliant: Failed {f}"
                if requirement in ("M", "CM"):
                    if requirement == "M":
                        print(f"{RED}Suite: Mandatory  : {report_suite_name}: {acs_results_summary[label]}{RESET}")
                    else:
                        print(f"{RED}Suite: Conditional-Mandatory  : {report_suite_name}: {acs_results_summary[label]}{RESET}")
                    overall_comp="Not Compliant"
                    mandatory_non_waived_list.append(report_suite_name)
                elif requirement == "EM":
                    print(f"Suite: Extension  : {report_suite_name}: {acs_results_summary[label]}")
                else:
                    print(f"Suite: Recommended: {report_suite_name}: {acs_results_summary[label]}")
                    if _SELECTED_SUITE_FILTER is not None:
                        overall_comp = "Not Compliant"
                    recommended_non_waived_list.append(report_suite_name)

    #Ensure suite-wise compliance lines for *all* discovered suites (including recommended)
    for skey, info in suite_fail_data.items():
        # If no label set, default to "Compliant" if fails=0, else "Not compliant", etc.
        label = compliance_label(skey)
        if label not in acs_results_summary:
            f = info["Failed"]
            fw = info["Failed_with_Waiver"]
            if (f + fw) == 0:
                acs_results_summary[label] = "Compliant"
            elif f == 0 and fw > 0:
                acs_results_summary[label] = "Compliant with waivers"
            else:
                acs_results_summary[label] = "Not compliant"

    # Step 4) Overall compliance
    if overall_comp == "Not Compliant":
        reason_parts = []

        # Build Mandatory part
        mandatory_parts = []
        if mandatory_missing_list:
            mandatory_parts.append(f"not run: {', '.join(mandatory_missing_list)}")
        if mandatory_non_waived_list:
            mandatory_parts.append(f"failed: {', '.join(mandatory_non_waived_list)}")

        if mandatory_parts:
            reason_parts.append(f"Mandatory - ({'; '.join(mandatory_parts)})")

        # Build Recommended part
        recommended_parts = []
        if recommended_missing_list:
            recommended_parts.append(f"not run: {', '.join(recommended_missing_list)}")
        if recommended_non_waived_list:
            recommended_parts.append(f"failed: {', '.join(recommended_non_waived_list)}")

        if recommended_parts:
            reason_parts.append(f"Recommended - ({'; '.join(recommended_parts)})")

        if reason_parts:
            overall_comp += f" : {' : '.join(reason_parts)}"
    elif overall_comp == "Compliant" and profile and _SELECTED_SUITE_FILTER and not has_filtered_evidence:
        if _SELECTED_SUITE_FILTER <= SUITE_OPTIONS.keys() - profile.suites:
            requested = ", ".join(sorted(_SELECTED_SUITE_FILTER))
            verb = "was" if len(_SELECTED_SUITE_FILTER) == 1 else "were"
            overall_comp = f"Not run — {requested} {verb} not selected for this {profile.profile.title()} run."
        else:
            overall_comp = "Not run — no test results for the requested suites."

    if custom and not profile.suites:
        overall_comp = "Not run — no suites selected for this Custom run."
    elif custom and "SCRT" in profile.suites and _SELECTED_SUITE_FILTER is None and overall_comp.startswith("Compliant"):
        # SCRT can run, but the parser does not produce a standalone SCRT verdict.
        overall_comp = "Not assessed — no suite verdict available for selected SCRT."
    acs_results_summary["Overall Compliance Result"] = overall_comp
    if overall_comp.startswith("Not Compliant"):
        print(f"\n{RED}SRS requirements compliance result: {overall_comp}{RESET}\n")
    elif overall_comp.startswith(("Compliant with waivers", "Not run", "Not assessed")):
        print(f"\n{YELLOW}SRS requirements compliance result: {overall_comp}{RESET}\n")
    else:
        print(f"\n{GREEN}SRS requirements compliance result: {overall_comp}{RESET}\n")

    if "Overall Compliance Results" in acs_results_summary:
        del acs_results_summary["Overall Compliance Results"]

    bbsr_selected = (
        _SELECTED_SUITE_FILTER is None
        or bool({"BBSR-TPM", "BBSR-FWTS", "BBSR-SCT"} & _SELECTED_SUITE_FILTER)
    )
    scmi_selected = _SELECTED_SUITE_FILTER is None or "SCMI" in _SELECTED_SUITE_FILTER

    bbsr_tpm  = acs_results_summary.get(compliance_label("BBSR-TPM"), "")
    bbsr_fwts = acs_results_summary.get(compliance_label("BBSR-FWTS"), "")
    bbsr_sct  = acs_results_summary.get(compliance_label("BBSR-SCT"), "")
    overall_str = acs_results_summary.get("Overall Compliance Result", "")

    # --- handle BBSR result ---
    def _is_missing(val: str) -> bool:
        return (not val) or val.lower().startswith("not run") or val.lower() == "not compliant: not run"

    _no_bbsr_logs = all(_is_missing(x) for x in (bbsr_tpm, bbsr_fwts, bbsr_sct))
    if not bbsr_selected:
        acs_results_summary.pop("BBSR compliance results", None)
    elif _no_bbsr_logs:
        acs_results_summary["BBSR compliance results"] = "Not run"
    else:
        # Gather which suites didn’t run vs. which failed non-waived
        missing_list_bbsr = []
        non_waived_list_bbsr = []
        waiver_seen = False

        for label, comp_str in [
            ("BBSR-TPM", bbsr_tpm),
            ("BBSR-FWTS", bbsr_fwts),
            ("BBSR-SCT", bbsr_sct),
        ]:
            low = (comp_str or "").lower()
            if low.startswith("not run") or (custom and _is_missing(low)):
                missing_list_bbsr.append(label)
            elif low.startswith("not compliant: failed"):
                non_waived_list_bbsr.append(label)
            elif "waiver" in low:
                waiver_seen = True

        if non_waived_list_bbsr or missing_list_bbsr:
            bbsr_comp = "Not Compliant"
            reason_parts = []
            if missing_list_bbsr:
                reason_parts.append(f"not run: {', '.join(missing_list_bbsr)}")
            if non_waived_list_bbsr:
                reason_parts.append(f"failed: {', '.join(non_waived_list_bbsr)}")
            if reason_parts:
                bbsr_comp += f" : Mandatory - ({'; '.join(reason_parts)})"
            acs_results_summary["BBSR compliance results"] = bbsr_comp
        elif waiver_seen:
            acs_results_summary["BBSR compliance results"] = "Compliant with waivers"
        else:
            acs_results_summary["BBSR compliance results"] = "Compliant"

    # Persist + print BBSR result with color
    if bbsr_selected:
        bbsr_comp_str = acs_results_summary["BBSR compliance results"]
        if bbsr_comp_str.lower().startswith("compliant with waivers"):
            print(f"{YELLOW}BBSR compliance results: {bbsr_comp_str}{RESET}\n")
        elif bbsr_comp_str.lower().startswith("compliant"):
            print(f"{GREEN}BBSR compliance results: {bbsr_comp_str}{RESET}\n")
        elif bbsr_comp_str.lower().startswith("not run"):
            print(f"BBSR compliance results: {bbsr_comp_str}\n")
        else:
            print(f"{RED}BBSR compliance results: {bbsr_comp_str}{RESET}\n")

    # --- handle SCMI result (DT only, separate from Overall Compliance) ---
    if DT_OR_SR_MODE == "DT" and scmi_selected:
        scmi_label = compliance_label("SCMI")
        scmi_status = acs_results_summary.get(scmi_label, "")
        if not scmi_status:
            acs_results_summary["SCMI compliance results"] = "Not Run"
        else:
            scmi_low = scmi_status.lower()
            if scmi_low.startswith("not run"):
                acs_results_summary["SCMI compliance results"] = "Not Run"
            elif scmi_low.startswith("not compliant: failed"):
                acs_results_summary["SCMI compliance results"] = "Not Compliant : Mandatory - (SCMI)"
            elif "waiver" in scmi_low:
                acs_results_summary["SCMI compliance results"] = "Compliant with waivers"
            elif scmi_low.startswith("compliant"):
                acs_results_summary["SCMI compliance results"] = "Compliant"
            else:
                acs_results_summary["SCMI compliance results"] = scmi_status

    if bbsr_selected:
        merged_results["Suite_Name: acs_info"]["ACS Results Summary"]["BBSR compliance results"] = (acs_results_summary.pop("BBSR compliance results", None))
    if DT_OR_SR_MODE == "DT" and scmi_selected:
        merged_results["Suite_Name: acs_info"]["ACS Results Summary"]["SCMI compliance results"] = (acs_results_summary.pop("SCMI compliance results", None))

    RENAME_SUITES_TO_STANDALONE = {
        "Suite_Name: DT Kselftest": "Suite_Name: Standalone",
        "Suite_Name: CAPSULE_UPDATE": "Suite_Name: Standalone",
        "Suite_Name: DT Validate": "Suite_Name: Standalone",
        "Suite_Name: Ethtool Test": "Suite_Name: Standalone",
        "Suite_Name: Read Write Check Block Devices": "Suite_Name: Standalone",
        "Suite_Name: EBBR Spin-table Usage Validation": "Suite_Name: Standalone",
        "Suite_Name: PSCI": "Suite_Name: Standalone",
        "Suite_Name: SMBIOS": "Suite_Name: Standalone",
        "Suite_Name: Network boot": "Suite_Name: Standalone",
        "Suite_Name: Runtime device mapping": "Suite_Name: Standalone",
        "Suite_Name: Reserved Memory Map": "Suite_Name: Standalone",
        "Suite_Name: DTB Alignment": "Suite_Name: Standalone",
        "Suite_Name: PcieOptionRomArchAudit": "Suite_Name: Standalone",
        "Suite_Name: FF-A": "Suite_Name: Standalone",
    }

    def _entry_to_list(entry):
        if isinstance(entry, list):
            return entry
        if (
            isinstance(entry, dict)
            and "test_results" in entry
            and isinstance(entry["test_results"], list)
        ):
            return entry["test_results"]
        return [entry]

    for old_key, new_key in RENAME_SUITES_TO_STANDALONE.items():
        if old_key in merged_results:
            old_data_list = _entry_to_list(merged_results.pop(old_key))
            merged_results.setdefault(new_key, [])
            merged_results[new_key].extend(old_data_list)

    # Recursive alphabetical sorting of entire JSON
    merged_results = recursive_sort(merged_results)

    with open(output_file, 'w') as outj:
        json.dump(merged_results, outj, indent=4)

def main():
    global _SELECTED_SUITE_FILTER

    parser = argparse.ArgumentParser(
        description="Merge suite JSONs + acs_info.json, store compliance lines inside 'ACS Results Summary'"
    )
    parser.add_argument("--mode", choices=["DT", "SR"], default=DT_OR_SR_MODE,
                        help="Explicit parser mode used for compliance and test category selection")
    parser.add_argument("--selected-suites", default="",
                        help="Comma-separated suite names to include in compliance reporting")
    parser.add_argument("--run-config", help="Archived SR configuration for the run being assessed")
    parser.add_argument("--test-category", default="",
                        help="Explicit test category JSON path; defaults to the bundled mode-specific file")
    parser.add_argument("output_file", help="Output merged JSON file")
    parser.add_argument("json_files", nargs='+',
                        help="List of JSON files to merge (including acs_info.json if present)")
    args = parser.parse_args()

    set_run_mode(args.mode, args.test_category or None)

    selected_suites = [s.strip() for s in args.selected_suites.split(",") if s.strip()]
    _SELECTED_SUITE_FILTER = build_selected_suite_filter(selected_suites)

    if args.run_config and (args.mode != "SR" or not Path(args.run_config).is_file()):
        parser.error("--run-config requires SR mode and an existing configuration file")
    try:
        profile = read_run_profile(args.run_config) if args.run_config else None
    except ValueError as exc:
        parser.error(str(exc))
    merge_json_files(args.json_files, args.output_file, profile)

if __name__ == "__main__":
    main()
