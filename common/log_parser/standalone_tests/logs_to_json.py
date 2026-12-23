#!/usr/bin/env python3
# Copyright (c) 2024-2026, Arm Limited or its affiliates. All rights reserved.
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

import sys
import re
import json
import os

# Test Suite Mapping
test_suite_mapping = {
    "dt_kselftest": {
        "Test_suite": "Peripherals",
        "Test_suite_description": "Validation for device tree",
        "Test_case_description": "Device Tree kselftests"
    },
    "dt_validate": {
        "Test_suite": "DTValidation",
        "Test_suite_description": "Validation for device tree",
        "Test_case_description": "Device Tree Validation"
    },
    "ethtool_test": {
        "Test_suite": "Network",
        "Test_suite_description": "Network validation",
        "Test_case_description": "Ethernet Tool Tests"
    },
    "read_write_check_blk_devices": {
        "Test_suite": "Boot sources",
        "Test_suite_description": "Checks for boot sources",
        "Test_case_description": "Read/Write Check on Block Devices"
    },
    "spin_table_check": {
        "Test_suite": "EBBR Spin-table Usage Validation",
        "Test_suite_description": (
            "Validates that spin-table CPU enablement is not exposed in the checked Devicetree artifacts"
        ),
        "Test_case_description": (
            "Checks for spin-table CPU enablement in Devicetree artifacts and "
            "evaluates the result according to the detected EBBR version."
        )
    },
    "capsule_update": {
        "Test_suite": "Capsule Update",
        "Test_suite_description": "Testing firmware capsule update mechanism",
        "Test_case_description": "Capsule Update Tests"
    },
    "psci_check": {
        "Test_suite": "PSCI",
        "Test_suite_description": "PSCI version check",
        "Test_case_description": "PSCI compliance"
    },
    "smbios": {
        "Test_suite": "SMBIOS",
        "Test_suite_description": "SMBIOS Table Validation",
        "Test_case_description": "UEFI SMBIOS table presence check"
    },
    "network_boot": {
        "Test_suite": "Network boot",
        "Test_suite_description": "Network validation",
        "Test_case_description": "Network Boot Test"
    },
    "runtime_dev_mapping": {
        "Test_suite": "EBBR requirements",
        "Test_suite_description": "Coverage of EBBR requirements",
        "Test_case_description": "Checks runtime device mapping conflict"
    },
    "reserved_memory_map": {
    "Test_suite": "Devicetree Reserved Memory Validation",
    "Test_suite_description": "Validates reserved-memory regions in the Devicetree against expected UEFI memory type and reservation requirements.",
    "Test_case_description": "Checks static reserved-memory nodes and memory reservation block entries for correct mapping and reservation behavior."
    },

    "dtb_alignment": {
    "Test_suite": "Devicetree Blob Alignment Validation",
    "Test_suite_description": "Validates that the Devicetree Blob address satisfies the required alignment constraints.",
    "Test_case_description": "Checks that the DTB table address is non-zero and aligned to an 8-byte boundary."
    },
    "pcie_option_rom_arch_audit": {
        "Test_suite": "PCIeOptionRomArchAudit",
        "Test_suite_description": "PCIe Option ROM architecture validation",
        "Test_case_description": (
            "Verify that PCIe Option ROM images contain a supported AArch64 UEFI "
            "image for the platform."
        )
    },
    "ffa": {
        "Test_suite": "FF-A Version Compatibility Test",
        "Test_suite_description": "FF-A version compatibility under EBBR 2.4.0 section 3.2.2",
        "Test_case_description": "Check firmware compatibility with FF-A caller version 1.2."
    },
}

def create_subtest(subtest_number, description, status, reason=""):
    # Each subtest structure
    result = {
        "sub_Test_Number": str(subtest_number),
        "sub_Test_Description": description,
        "sub_test_result": {
            "PASSED": 1 if status == "PASSED" else 0,
            "FAILED": 1 if status == "FAILED" else 0,
            "FAILED_WITH_WAIVER": 0,  # We'll keep 0 by default unless set by external waiver logic
            "ABORTED": 0,
            "SKIPPED": 1 if status == "SKIPPED" else 0,
            "WARNINGS": 1 if status == "WARNINGS" else 0,
            "pass_reasons": [reason] if (status == "PASSED" and reason) else [],
            "fail_reasons": [reason] if (status == "FAILED" and reason) else [],
            "abort_reasons": [],
            "skip_reasons": [reason] if (status == "SKIPPED" and reason) else [],
            "warning_reasons": [reason] if (status == "WARNINGS" and reason) else [],
            "waiver_reason": ""  # Will be filled by waiver logic if needed
        }
    }
    return result

ansi_escape = re.compile(r'\x1B\[[0-9;]*[A-Za-z]')

def update_suite_summary(suite_summary, status):
    if status in ["PASSED", "FAILED", "SKIPPED", "ABORTED", "WARNINGS"]:
        key = f"total_{status.lower()}"
        suite_summary[key] += 1

def parse_dt_kselftest_log(log_data):
    test_suite_key = "dt_kselftest"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    subtest_number = 1
    for line in log_data:
        line = line.strip()
        # Typical pattern: '# ok 1 description'
        subtest_match = re.match(r'# (ok|not ok) (\d+) (.+)', line)
        if subtest_match:
            status_str = subtest_match.group(1)
            description_and_status = subtest_match.group(3)

            if '# SKIP' in description_and_status:
                status = 'SKIPPED'
                description = description_and_status.replace('# SKIP', '').strip()
            else:
                description = description_and_status.strip()
                status = 'PASSED' if status_str == 'ok' else 'FAILED'

            sub = create_subtest(subtest_number, description, status)
            current_test["subtests"].append(sub)
            current_test["test_suite_summary"][f"total_{status.lower()}"] += 1
            suite_summary[f"total_{status.lower()}"] += 1
            subtest_number += 1

    # >>> REMOVE EMPTY REASON ARRAYS <<<
    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]
        if not subres["pass_reasons"]:
            del subres["pass_reasons"]
        if not subres["fail_reasons"]:
            del subres["fail_reasons"]
        if not subres["abort_reasons"]:
            del subres["abort_reasons"]
        if not subres["skip_reasons"]:
            del subres["skip_reasons"]
        if not subres["warning_reasons"]:
            del subres["warning_reasons"]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }

def parse_dt_validate_log(log_data):
    test_suite_key = "dt_validate"
    mapping = test_suite_mapping[test_suite_key]

    # Detect if dt-validate crashed with traceback while having no parsed entries
    saw_traceback = any("Traceback (most recent call last):" in line for line in log_data)
    no_entries = any(re.search(r"INFO\s+parse:\s*0\s+entries", line) for line in log_data)

    # If both conditions are true, abort immediately — do not create JSON
    if saw_traceback and no_entries:
        sys.exit(1)

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    subtest_number = 1
    start_processing = False
    for line in log_data:
        line = line.strip()
        # enable parsing only after marker
        if not start_processing:
            if line.lower().startswith("non-ignored entries"):
                start_processing = True
            continue
        # skip underline dashes after marker
        if line.startswith("---"):
            continue

        # --- normalize new table rows to legacy format & skip noise ---
        m_tab = re.match(
            r'^\s*(\S.*?)\s+.*?\b(error|warning)\b\s*(.*)\s*$' , line, flags=re.IGNORECASE
        )
        if m_tab:
            node = m_tab.group(1).strip()
            status = m_tab.group(2).lower()
            msg = m_tab.group(3).strip()
            if node and status in ['error', 'warning']:
                if status == 'error':
                    status = 'FAILED'
                    sub = create_subtest(subtest_number, node, status, reason=msg)
                    current_test["subtests"].append(sub)
                    current_test["test_suite_summary"]["total_failed"] += 1
                    suite_summary["total_failed"] += 1
                else:
                    status = 'WARNINGS'
                    sub = create_subtest(subtest_number, node, status, reason=msg)
                    sub["sub_test_result"]["WARNINGS"] = 1
                    sub["sub_test_result"]["warning_reasons"] = [msg]
                    current_test["subtests"].append(sub)
                    current_test["test_suite_summary"]["total_warnings"] += 1
                    suite_summary["total_warnings"] += 1

                subtest_number += 1

    if not current_test["subtests"]:
        sub = create_subtest(1, "dt-validate", "PASSED", reason="No warnings or errors")
        current_test["subtests"].append(sub)
        current_test["test_suite_summary"]["total_passed"] += 1
        suite_summary["total_passed"] += 1

    # >>> REMOVE EMPTY REASON ARRAYS <<<
    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]
        if not subres["pass_reasons"]:
            del subres["pass_reasons"]
        if not subres["fail_reasons"]:
            del subres["fail_reasons"]
        if not subres["abort_reasons"]:
            del subres["abort_reasons"]
        if not subres["skip_reasons"]:
            del subres["skip_reasons"]
        if not subres["warning_reasons"]:
            del subres["warning_reasons"]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }


def parse_ethtool_test_log(log_data):
    test_suite_key = "ethtool_test"
    mapping = test_suite_mapping[test_suite_key]

    # Initialize counters
    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0,
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy(),
    }

    # Clean up ANSI and join
    log_data = [re.sub(ansi_escape, "", line) for line in log_data]
    full_text = "\n".join(log_data)

    # Only keep lines after SUMMARY
    summary_match = re.search(r"^\s*SUMMARY\s*$", full_text, re.M)
    if summary_match:
        full_text = full_text[summary_match.start():]
    else:
        return {"test_results": [current_test], "suite_summary": suite_summary}

    # Detected Interfaces
    detected_interfaces = []
    m_di = re.search(r"Detected Interfaces\s*:.*\(([^)]*)\)", full_text)
    if m_di:
        detected_interfaces = [x.strip() for x in m_di.group(1).split(",") if x.strip()]

    subtest_number = 1
    if detected_interfaces:
        desc = f"Detected Interfaces: {', '.join(detected_interfaces)}"
        sub = create_subtest(subtest_number, desc, "PASSED")
        current_test["subtests"].append(sub)
        update_suite_summary(current_test["test_suite_summary"], "PASSED")
        suite_summary["total_passed"] += 1
        subtest_number += 1

    # Split interface per blocks
    blocks = re.split(r"(?m)^\s*Interface\s+(\S+)\s*$", full_text)
    for idx in range(1, len(blocks), 2):
        iface = blocks[idx]
        section = blocks[idx + 1]

        for line in section.splitlines():
            s = line.strip()
            if not s or s.startswith(("INFO:", "DEBUG:", "CHECK:", "Detected Interfaces", "=")):
                continue

            if re.search(r":\s*(YES|NO)\s*(?:\(|$)", s, re.IGNORECASE):
                continue

            m = re.match(r"^(.*?)\s*:\s*(PASSED|FAILED|SKIPPED|WARNING)(?:\s*\((.*?)\))?\s*$", s)
            if not m:
                continue

            raw_name = m.group(1).strip()
            status = m.group(2).strip()
            reason = (m.group(3) or "").strip()

            # Test Description with interface for readabitlity in logs
            lname = raw_name.lower()
            if lname.startswith("bring up"):
                desc = f"Bring up interface {iface}"
            elif lname.startswith("ethtool self tests"):
                desc = f"ethtool self-tests on {iface}"
            elif lname.startswith("link detected"):
                desc = f"Link {'detected' if status == 'PASSED' else 'not detected'} on {iface}"
            elif lname.startswith("ipv4 dhcp"):
                desc = f"IPv4 DHCP on {iface}"
            elif lname.startswith("ipv4 address present"):
                desc = f"IPv4 address present on {iface}"
            elif lname.startswith("gateway address present"):
                desc = f"Gateway address present on {iface}"
            elif lname.startswith("ping gateway"):
                desc = f"Ping to router/gateway on {iface}"
            elif lname.startswith("ping www.arm.com"):
                desc = f"Ping to www.arm.com on {iface}"
            elif lname.startswith("ipv6 address present"):
                desc = f"IPv6 address present on {iface}"
            elif lname.startswith("ping ipv6.google.com"):
                desc = f"Ping ipv6.google.com (IPv6) on {iface}"
            elif lname.startswith("wget and curl"):
                desc = f"wget and curl functionality on {iface}"
            elif lname.startswith("ethtool compliance"):
                desc = "Ethtool Compliance"
            else:
                desc = f"{raw_name} on {iface}"

            sub = create_subtest(subtest_number, desc, status, reason)
            if status == "WARNING":
                sub["sub_test_result"]["WARNINGS"] = 1
                if reason:
                    sub["sub_test_result"]["warning_reasons"] = [reason]
                tot_status = "WARNINGS"
            else:
                tot_status = status
            current_test["subtests"].append(sub)
            update_suite_summary(current_test["test_suite_summary"], tot_status)
            suite_summary[f"total_{tot_status.lower()}"] += 1
            subtest_number += 1

    # Cleanup empty reason arrays
    for st in current_test["subtests"]:
        r = st["sub_test_result"]
        for key in ["pass_reasons", "fail_reasons", "abort_reasons", "skip_reasons", "warning_reasons"]:
            if not r.get(key):
                del r[key]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }


def parse_read_write_check_blk_devices_log(log_data):
    test_suite_key = "read_write_check_blk_devices"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    subtest_number = 1
    i = 0
    while i < len(log_data):
        line = log_data[i].strip()
        if "INFO: Detected following block devices with lsblk command :" in line:
            i += 1
            while i < len(log_data) and log_data[i].strip() and not log_data[i].startswith("INFO"):
                i += 1
            continue

        elif line.startswith("INFO: Block device :"):
            device_name = line.split(":")[-1].strip()
            i += 1

            # raw device check
            if i < len(log_data) and (
                "treating as raw device." in log_data[i]
                or "No valid partition table found for" in log_data[i]
            ):
                # Skip the "treating as raw device" line
                i += 1

                # Now parse lines related to the raw device until next "INFO: Block device :" or "********"
                while i < len(log_data):
                    raw_line = log_data[i].strip()
                    # Stop if we've hit another device or end-of-section
                    if raw_line.startswith("INFO: Block device :") or raw_line.startswith("****************************************************************"):
                        break

                    # Look for the read test lines: "Performing block read on /dev/XYZ"
                    if "Performing block read on" in raw_line:
                        # Next lines might say "Block read on /dev/XYZ successful" or "failed"
                        i += 1
                        read_status = "FAILED"
                        read_reason = "Block read result not found"
                        if i < len(log_data):
                            possible_result = log_data[i].strip()
                            if "Block read on" in possible_result:
                                if "successful" in possible_result:
                                    read_status = "PASSED"
                                else:
                                    read_status = "FAILED"
                                read_reason = possible_result
                                i += 1

                        # Create a subtest for the raw read
                        desc_read = f"Read check on Raw device {device_name}"
                        sub_read = create_subtest(subtest_number, desc_read, read_status, reason=read_reason)
                        current_test["subtests"].append(sub_read)
                        update_suite_summary(current_test["test_suite_summary"], read_status)
                        suite_summary[f"total_{read_status.lower()}"] += 1
                        subtest_number += 1

                        # Now see if we have a write check (passed/failed) or skip
                        # e.g. "INFO: /dev/sda is mounted, skipping write test."
                        # or "Do you want to perform a write check on /dev/sda? (yes/no): yes"
                        if i < len(log_data) and "is mounted, skipping write test" in log_data[i]:
                            write_reason = log_data[i].strip()
                            write_status = "SKIPPED"
                            i += 1
                            desc_write = f"Write check on Raw device {device_name}"
                            sub_write = create_subtest(subtest_number, desc_write, write_status, reason=write_reason)
                            current_test["subtests"].append(sub_write)
                            update_suite_summary(current_test["test_suite_summary"], write_status)
                            suite_summary[f"total_{write_status.lower()}"] += 1
                            subtest_number += 1

                        elif i < len(log_data) and "Do you want to perform a write check on" in log_data[i]:

                            # If user said yes/no
                            prompt_line = log_data[i].strip()
                            if "yes" in prompt_line.lower():
                                i += 1
                                ws = None
                                wr = "No explicit write-check result found"
                                while i < len(log_data):
                                    w_line = log_data[i].strip()
                                    if w_line.startswith("INFO: Block device :") or w_line.startswith("****************************************************************"):
                                        break
                                    if "INFO: write check passed on" in w_line:
                                        ws = "PASSED"
                                        wr = w_line
                                        i += 1
                                        break
                                    if "INFO: write check failed on" in w_line:
                                        ws = "FAILED"
                                        wr = w_line
                                        i += 1
                                        break
                                    i += 1

                                # no user input for yes/no for write check:
                                if not ws:
                                    ws = "SKIPPED"
                                    wr = "User did not choose the prompt"

                                desc_write = f"Write check on Raw device {device_name}"
                                sub_write = create_subtest(subtest_number, desc_write, ws, reason=wr)
                                current_test["subtests"].append(sub_write)
                                update_suite_summary(current_test["test_suite_summary"], ws)
                                suite_summary[f"total_{ws.lower()}"] += 1
                                subtest_number += 1
                            else:
                                # User said no or timed out
                                write_status = "SKIPPED"
                                write_reason = "Write check skipped due to user input or timeout"
                                while i < len(log_data):
                                    if (log_data[i].strip().startswith("INFO: Block device :")
                                        or log_data[i].strip().startswith("****************************************************************")):
                                        break
                                    i += 1
                                desc_write = f"Write check on Raw device {device_name}"
                                sub_write = create_subtest(subtest_number, desc_write, write_status, reason=write_reason)
                                current_test["subtests"].append(sub_write)
                                update_suite_summary(current_test["test_suite_summary"], write_status)
                                suite_summary[f"total_{write_status.lower()}"] += 1
                                subtest_number += 1

                    else:
                        i += 1

                # Done handling raw device lines; go to next device
                continue

            if i < len(log_data) and "Invalid partition table or not found for" in log_data[i]:
                status = "FAILED"
                reason = log_data[i].strip()
                desc = f"Partition table check on {device_name}"
                sub = create_subtest(subtest_number, desc, status, reason=reason)
                current_test["subtests"].append(sub)
                update_suite_summary(current_test["test_suite_summary"], status)
                suite_summary[f"total_{status.lower()}"] += 1
                subtest_number += 1
                i += 1
                continue

            while i < len(log_data):
                line = log_data[i].strip()
                if line.startswith("INFO: Partition :"):
                    partition_match = re.match(r'INFO: Partition :\s+(\S+)', line)
                    if partition_match:
                        partition_name = partition_match.group(1)
                    else:
                        partition_name = "Unknown"

                    i += 1
                    if i < len(log_data):
                        next_line = log_data[i].strip()
                        # 1) PRECIOUS => single SKIPPED subtest
                        if "is PRECIOUS" in next_line:
                            status = "SKIPPED"
                            reason = next_line
                            desc = f"Read/Write check on Partition {partition_name}"
                            sub = create_subtest(subtest_number, desc, status, reason=reason)
                            current_test["subtests"].append(sub)
                            update_suite_summary(current_test["test_suite_summary"], status)
                            suite_summary[f"total_{status.lower()}"] += 1
                            subtest_number += 1

                            while i < len(log_data):
                                if (log_data[i].strip().startswith("INFO: Partition :")
                                    or log_data[i].strip().startswith("INFO: Block device :")
                                    or log_data[i].strip().startswith("****************************************************************")):
                                    break
                                i += 1

                        # 2) "Performing block read on"
                        elif "Performing block read on" in next_line:
                            i += 1
                            read_status = "FAILED"
                            read_reason = "Block read result not found"
                            while i < len(log_data):
                                read_line = log_data[i].strip()
                                if (read_line.startswith("INFO: Partition :") or
                                    read_line.startswith("INFO: Block device :") or
                                    read_line.startswith("****************************************************************")):
                                    break
                                if "Block read on" in read_line:
                                    if "successful" in read_line:
                                        read_status = "PASSED"
                                    else:
                                        read_status = "FAILED"
                                    read_reason = read_line
                                    i += 1
                                    break
                                i += 1

                            # Create subtest for READ
                            read_desc = f"Read check on Partition {partition_name}"
                            read_sub = create_subtest(subtest_number, read_desc, read_status, reason=read_reason)
                            current_test["subtests"].append(read_sub)
                            update_suite_summary(current_test["test_suite_summary"], read_status)
                            suite_summary[f"total_{read_status.lower()}"] += 1
                            subtest_number += 1

                            # 3) check skip line or write prompt
                            write_status = None
                            write_reason = ""
                            if i < len(log_data) and "is mounted, skipping write test" in log_data[i]:
                                write_status = "SKIPPED"
                                write_reason = log_data[i].strip()
                                i += 1

                                write_desc = f"Write check on Partition {partition_name}"
                                write_sub = create_subtest(subtest_number, write_desc, write_status, reason=write_reason)
                                current_test["subtests"].append(write_sub)
                                update_suite_summary(current_test["test_suite_summary"], write_status)
                                suite_summary[f"total_{write_status.lower()}"] += 1
                                subtest_number += 1

                            elif i < len(log_data) and "Do you want to perform a write check on" in log_data[i]:
                                prompt_line = log_data[i].strip()
                                if "yes" in prompt_line.lower():
                                    i += 1
                                    ws = None
                                    wr = "No explicit write-check result found"
                                    while i < len(log_data):
                                        w_line = log_data[i].strip()
                                        if (w_line.startswith("INFO: Partition :")
                                            or w_line.startswith("INFO: Block device :")
                                            or w_line.startswith("****************************************************************")):
                                            break
                                        if "INFO: write check passed on" in w_line:
                                            ws = "PASSED"
                                            wr = w_line
                                            i += 1
                                            break
                                        if "INFO: write check failed on" in w_line:
                                            ws = "FAILED"
                                            wr = w_line
                                            i += 1
                                            break
                                        i += 1

                                    if not ws:
                                        ws = "SKIPPED"
                                        wr = "User did not choose the prompt"
                                    write_status = ws
                                    write_reason = wr
                                else:
                                    write_status = "SKIPPED"
                                    write_reason = "Write check skipped due to user input or timeout"
                                    while i < len(log_data):
                                        if (log_data[i].strip().startswith("INFO: Partition :")
                                            or log_data[i].strip().startswith("INFO: Block device :")
                                            or log_data[i].strip().startswith("****************************************************************")):
                                            break
                                        i += 1

                                if write_status:
                                    write_desc = f"Write check on Partition {partition_name}"
                                    write_sub = create_subtest(subtest_number, write_desc, write_status, reason=write_reason)
                                    current_test["subtests"].append(write_sub)
                                    update_suite_summary(current_test["test_suite_summary"], write_status)
                                    suite_summary[f"total_{write_status.lower()}"] += 1
                                    subtest_number += 1

                        else:
                            i += 1

                elif line.startswith("INFO: Block device :") or line.startswith("****************************************************************"):
                    break
                else:
                    i += 1
            continue
        else:
            i += 1

    # >>> REMOVE EMPTY REASON ARRAYS <<<
    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]
        if not subres.get("pass_reasons", []):
            del subres["pass_reasons"]
        if not subres.get("fail_reasons", []):
            del subres["fail_reasons"]
        if not subres.get("abort_reasons", []):
            del subres["abort_reasons"]
        if not subres.get("skip_reasons", []):
            del subres["skip_reasons"]
        if not subres.get("warning_reasons", []):
            del subres["warning_reasons"]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }


###############################################################################
# EBBR Spin-table Usage Validation Parse
###############################################################################
def parse_spin_table_check(log_data):
    test_suite_key = "spin_table_check"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    result_map = {
        "PASS": "PASSED",
        "FAIL": "FAILED",
        "WARNING": "WARNINGS",
        "SKIP": "SKIPPED"
    }

    result = None
    reasons = []
    capture_reasons = False

    for raw_line in log_data:
        line = raw_line.strip()

        if line.startswith("RESULT:"):
            raw_result = line.split(":", 1)[1].strip().upper()
            result = result_map.get(raw_result)

            if result is None:
                raise ValueError(
                    f"Unsupported spin-table checker result: {raw_result}"
                )

            capture_reasons = True
            continue

        if not capture_reasons:
            continue

        if line.startswith("INFO:"):
            info = line.split(":", 1)[1].strip()

            # PSCI information is diagnostic only and is not part of
            # the compliance reason displayed in JSON/HTML.
            if "PSCI" in info.upper():
                break

            reasons.append(info)
            continue

        #Notes lines are diagnostic and must not be displayed as reasons.
        if line.startswith("NOTE:"):
            break

    if result is None:
        raise ValueError("Spin-table checker RESULT line was not found.")

    sub = create_subtest(
        1,
        "EBBR Spin-table Usage Validation",
        result
    )

    reason_key = {
        "PASSED": "pass_reasons",
        "FAILED": "fail_reasons",
        "WARNINGS": "warning_reasons",
        "SKIPPED": "skip_reasons"
    }[result]

    sub["sub_test_result"][reason_key] = reasons

    current_test["test_result"] = result
    current_test["subtests"].append(sub)

    update_suite_summary(
        current_test["test_suite_summary"],
        result
    )

    update_suite_summary(
        suite_summary,
        result
    )

    # Keep the JSON consistent with the existing standalone parsers:
    # remove unused reason arrays.
    for key in (
        "pass_reasons",
        "fail_reasons",
        "abort_reasons",
        "skip_reasons",
        "warning_reasons"
    ):
        if not sub["sub_test_result"].get(key):
            sub["sub_test_result"].pop(key, None)

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }


def _parse_negative_capsule_generation(lines):
    """Describe the final attempt to prepare a trusted pair of negative capsules."""
    generation_header = re.compile(
        r"(?:Test:\s*)?Testing\s+generation\s+of\s+negative\s+capsules\s+"
        r"from\s+signed_capsule\.bin", re.IGNORECASE
    )
    test_header = re.compile(r"^(?:Testing\b|Test:\s*)", re.IGNORECASE)
    attempts = []
    current = None
    for raw_line in lines:
        line = ansi_escape.sub("", raw_line).strip().lstrip("\ufeff")
        if generation_header.fullmatch(line):
            current = []
            attempts.append(current)
        elif test_header.match(line):
            current = None
        elif current is not None and line and not re.fullmatch(
                r"Test[_\s]Info", line, re.IGNORECASE):
            current.append(line)

    if not attempts:
        return None

    # A tool invocation or a published individual file does not commit the pair.
    # In particular, publication and synchronization failures invalidate both.
    latest = attempts[-1]
    success = any(re.fullmatch(
        r"Successfully generated unauth\.bin and tampered\.bin on-device\.?|"
        r"Using existing pre-generated negative capsule variants; "
        r"skipping on-device generation\.?", line, re.IGNORECASE
    ) for line in latest)
    unsupported = any(re.match(
        r"^(?:Insufficient (?:memory|storage) for on-device capsule variant generation|"
        r"Insufficient storage to generate capsule variants|"
        r"WARNING: Target system does not have sufficient memory to generate "
        r"unauth\.bin and tampered\.bin on-device)\b", line, re.IGNORECASE
    ) for line in latest)
    failed = any(re.match(
        r"^(?:signed_capsule\.bin not present\b|"
        r"capsule-tool\.py not found or not readable\b|"
        r"Invalid capsule memory threshold configuration\b|Failed to\b|"
        r"Capsule variant generation or setup failed on-device\b|"
        r"Capsule update setup has failed\b|ERROR(?:\s|:))", line, re.IGNORECASE
    ) for line in latest)

    if failed:
        status = "FAILED"
        explanation = (
            "Negative capsule generation or setup failed; a usable pair of "
            "unauth.bin and tampered.bin was not confirmed."
        )
    elif success and unsupported:
        status = "FAILED"
        explanation = (
            "The final generation attempt contains conflicting success and unsupported results."
        )
    elif success:
        status = "PASSED"
        explanation = (
            "Negative capsule preparation completed. This result does not assess "
            "firmware capsule-update behavior."
        )
    elif unsupported:
        status = "SKIPPED"
        explanation = (
            "On-device generation is unsupported with the available resources; "
            "firmware capsule-update support was not assessed by this result. "
            "Generate unauth.bin and tampered.bin from the same signed_capsule.bin "
            "offline, then copy them into /mnt/acs_tests/app before running capsule update."
        )
    else:
        status = "FAILED"
        explanation = (
            "The final generation attempt is incomplete or interrupted: no completed "
            "generation or reuse result was recorded for unauth.bin and tampered.bin."
        )

    reasons = [explanation]
    if len(attempts) > 1:
        reasons.append(f"Final generation attempt ({len(attempts)} of {len(attempts)}):")
    reasons.extend(latest)
    for number, previous in enumerate(attempts[:-1], 1):
        reasons.append(f"Previous generation attempt {number} (superseded; not counted):")
        reasons.extend(previous)
    return status, reasons


# PARSER FOR CAPSULE UPDATE
def parse_capsule_update_logs(capsule_update_log_path, capsule_on_disk_log_path, capsule_test_results_log_path):
    test_suite_key = "capsule_update"
    mapping = {
        "Test_suite": "Capsule Update",
        "Test_suite_description": "Tests for automatic capsule update",
        "Test_case_description": "Capsule Update"
    }

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    def read_file_lines(path, encoding='utf-8'):
        try:
            with open(path, 'r', encoding=encoding, errors='ignore') as f:
                return f.readlines()
        except:
            return []

    update_lines = read_file_lines(capsule_update_log_path, encoding='utf-16')
    on_disk_lines = read_file_lines(capsule_on_disk_log_path, encoding='utf-16')
    results_lines = read_file_lines(capsule_test_results_log_path, encoding='utf-8')

    subtest_number = 1

    def add_subtest(desc, status, reason=""):
        nonlocal subtest_number
        if status.lower() == "warning":
            status = "WARNINGS"
        sub = create_subtest(subtest_number, desc, status, reason)
        current_test["subtests"].append(sub)
        update_suite_summary(current_test["test_suite_summary"], status)
        suite_summary[f"total_{status.lower()}"] += 1
        subtest_number += 1

    # PARSE capsule-update.log
    i = 0
    while i < len(update_lines):
        line = update_lines[i].strip()
        match = re.match(r"Testing\s+(unauth\.bin|tampered\.bin)\s+update", line, re.IGNORECASE)
        if match:
            test_desc = line
            test_info = ""
            result = "FAILED"
            i += 1
            while i < len(update_lines):
                cur = update_lines[i].strip()
                if re.match(r"Testing\s+", cur, re.IGNORECASE):
                    i -= 1
                    break
                elif re.match(r"Test[_\s]Info", cur, re.IGNORECASE):
                    i += 1
                    info_lines = []
                    while i < len(update_lines):
                        info_line = update_lines[i].strip()
                        if re.match(r"Testing\s+", info_line, re.IGNORECASE):
                            i -= 1
                            break
                        info_lines.append(info_line)
                        i += 1
                    test_info = "\n".join(info_lines)
                    if "failed to update capsule" in test_info.lower():
                        result = "PASSED"
                    elif "not present" in test_info.lower():
                        result = "FAILED"
                    elif "succeed to write" in test_info.lower():
                        result = "PASSED"
                    else:
                        result = "FAILED"
                    break
                else:
                    i += 1
            add_subtest(test_desc, result, reason=test_info.splitlines())
        i += 1

    # PARSE capsule-on-disk.log
    i = 0
    while i < len(on_disk_lines):
        line = on_disk_lines[i].strip()
        match = re.match(r"Testing\s+signed_capsule\.bin\s+OD\s+update", line, re.IGNORECASE)
        if match:
            test_desc = line
            test_info = ""
            result = "FAILED"
            i += 1
            while i < len(on_disk_lines):
                cur = on_disk_lines[i].strip()
                if re.match(r"Testing\s+", cur, re.IGNORECASE):
                    i -= 1
                    break
                elif re.match(r"Test[_\s]Info", cur, re.IGNORECASE):
                    i += 1
                    info_lines = []
                    while i < len(on_disk_lines):
                        info_line = on_disk_lines[i].strip()
                        if re.match(r"Testing\s+", info_line, re.IGNORECASE):
                            i -= 1
                            break
                        info_lines.append(info_line)
                        i += 1
                    test_info = "\n".join(info_lines)
                    if "signed_capsule.bin not present" in test_info.lower():
                        result = "FAILED"
                    elif "uefi capsule update has failed" in test_info.lower():
                        result = "FAILED"
                    elif "succeed to write signed_capsule.bin" in test_info.lower():
                        result = "PASSED"
                    else:
                        result = "WARNINGS"
                        warning_reason = "Unable to redirect -OD logs to capsule-on-disk.log, possibly due to platform reset or unexpected interruption."
                        test_info = warning_reason
                    break
                else:
                    i += 1
            add_subtest(test_desc, result, reason=test_info.splitlines())
        i += 1

    # PARSE capsule_test_results.log
    i = 0
    while i < len(results_lines):
        line = results_lines[i].strip()
        sanity_match = re.match(r"Testing\s+signed_capsule\.bin\s+sanity", line, re.IGNORECASE)
        esrt_match = re.match(r"(Testing|Test:\s+Testing)\s+ESRT\s+FW\s+version\s+update", line, re.IGNORECASE)
        capsule_ondisk_match = re.match(r"(Testing|Test:\s+Testing)\s+Capsule\s+On\s*-\s*Disk\s+Update\s+Reporting\s+Variables",
                                       line, re.IGNORECASE)
        if sanity_match:
            test_desc = line
            test_info = ""
            result = "PASSED"
            i += 1
            while i < len(results_lines):
                cur = results_lines[i].strip()
                if re.match(r"Testing\s+", cur, re.IGNORECASE) or re.match(r"Test:\s+", cur, re.IGNORECASE):
                    i -= 1
                    break
                elif "error sanity_check_capsule" in cur.lower():
                    result = "FAILED"
                    test_info = cur
                    break
                elif "warning" in cur.lower():
                    result = "PASSED"
                    test_info = cur
                    break
                else:
                    i += 1
            add_subtest(test_desc, result, reason=test_info.splitlines())

        elif esrt_match:
            test_desc = "Testing ESRT FW version update"
            test_info_lines = []
            result = "FAILED"
            any_failed = False
            overall = None
            last_info_idx = -1
            i += 1
            while i < len(results_lines):
                cur = results_lines[i].strip()
                if re.match(r"Testing\s+", cur, re.IGNORECASE) or re.match(r"Test:\s+", cur, re.IGNORECASE):
                    i -= 1
                    break
                elif cur.lower().startswith("info:"):
                    info_text = cur[len("INFO:"):].strip()
                    test_info_lines.append(info_text)
                    last_info_idx = len(test_info_lines) - 1
                    i += 1
                elif cur.lower().startswith("results:"):
                    outcome_line = cur[len("RESULTS:"):].strip()
                    if re.search(r"overall\s+capsule\s+update\s+result", outcome_line, re.IGNORECASE):
                        overall = "PASSED" if "PASSED" in outcome_line.upper() else "FAILED"
                    else:
                        # tag the last INFO with this outcome
                        outcome = "FAILED" if "FAILED" in outcome_line.upper() else ("PASSED" if "PASSED" in outcome_line.upper() else None)
                        if outcome == "FAILED":
                            any_failed = True
                        if last_info_idx >= 0 and outcome:
                            test_info_lines[last_info_idx] = f"{test_info_lines[last_info_idx]} - {outcome}"
                    i += 1
                else:
                    i += 1
            if overall:
                result = overall
            else:
                result = "FAILED" if any_failed else "PASSED"
            add_subtest(test_desc, result, reason=test_info_lines)

        elif capsule_ondisk_match:
            test_desc = "Testing Capsule On-Disk Update Reporting Variables"
            test_info_lines = []
            result = "FAILED"
            i += 2
            overall_re = re.compile(
                r"^RESULTS:\s*Overall\s+Capsule\s+On\-Disk\s+Update\s+Reporting\s+Variables\s+Result\s*:\s*([A-Za-z_]+)\b",
                re.IGNORECASE)

            prefix_re = re.compile(r"^(INFO|RESULTS):\s*", re.IGNORECASE)
            while i < len(results_lines):
                cur_raw = results_lines[i].rstrip("\n")
                cur = cur_raw.strip()

                m = overall_re.match(cur)
                if m:
                    # include the overall line in the captured block (optional)
                    test_info_lines.append(prefix_re.sub("", cur_raw.strip()))
                    result = m.group(1).upper()
                    break
                # capture everything in the block
                cleaned = prefix_re.sub("", cur_raw.strip())
                test_info_lines.append(cleaned)
                i += 1
            add_subtest(test_desc, result, reason=test_info_lines)

        i += 1

    # Append the preparation result without renumbering existing firmware checks.
    # Only the detailed results log is authoritative; on-disk logs may contain a
    # duplicate generation heading written while reporting a setup failure.
    generation = _parse_negative_capsule_generation(results_lines)
    if generation is not None:
        status, reasons = generation
        add_subtest(
            "Negative capsule preparation",
            status, reason=reasons
        )

    # >>> REMOVE EMPTY REASON ARRAYS <<<
    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]
        if not subres["pass_reasons"]:
            del subres["pass_reasons"]
        if not subres["fail_reasons"]:
            del subres["fail_reasons"]
        if not subres["abort_reasons"]:
            del subres["abort_reasons"]
        if not subres["skip_reasons"]:
            del subres["skip_reasons"]
        if not subres["warning_reasons"]:
            del subres["warning_reasons"]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }
def parse_resv_mem_map(log_data):
    test_suite_key = "reserved_memory_map"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    subtest_number = 1
    pass_reasons_mrb= []
    pass_reasons_resv = []
    reason_lines_resv = []
    reason_lines_mrb = []
    overall_result = None
    overall_errors = []
    warning_lines = []

    for line in log_data:
        line = line.strip()

        if line.startswith("ERROR: Reserved-memory"):
            reason_lines_resv.append(line)

        if line.startswith("ERROR: Memory Reservation Block"):
            reason_lines_mrb.append(line)
        if line.startswith("INFO:") and "fully covered" in line:
            if "Reserved-memory range" in line:
                pass_reasons_resv.append(line.split("INFO:", 1)[1].strip())
            if "Memory Reservation Block" in line:
                pass_reasons_mrb.append(line.split("INFO:", 1)[1].strip())
        if "SKIPPED" in line:
            if "Reserved Memory Map Compliance Test" in line:
                reason_lines_resv.append(line.split("(", 1)[1].rstrip(")"))
            elif "Memory Reservation Block Compliance Test" in line:
                if "no MRB entries present" in line:
                     reason_lines_mrb.append( "In DTB there is no MRB entries present, so the test is skipped")
                else:
                     reason_lines_mrb.append(line.split("(", 1)[1].rstrip(")"))
        
        if line.startswith("ERROR:"):
            overall_errors.append(line)

        if line.startswith("DEBUG:"):
            warning_lines.append(line)

        if line.startswith("RESULTS:"):
            overall_result = line.split(":", 1)[1].strip()

        if (
            "Reserved Memory Map Compliance Test:" in line
            or "Memory Reservation Block Compliance Test:" in line
        ):
            match = re.match(
                r"^INFO:\s+(.+?):\s+(PASSED|FAILED|SKIPPED)",
                line,
            )

            if not match:
                continue

            test_desc = match.group(1)
            result = match.group(2)
            if test_desc == "Reserved Memory Map Compliance Test":
                reason = ",".join(reason_lines_resv)
            else:
                reason = ",".join(reason_lines_mrb)           
            if result == "PASSED":
                if test_desc == "Reserved Memory Map Compliance Test":
                    reason = "\n".join(pass_reasons_resv)
                else:
                    reason = "\n".join(pass_reasons_mrb)

            sub = create_subtest(
                subtest_number,
                test_desc,
                result,
                reason=reason,
            )

            current_test["subtests"].append(sub)

            update_suite_summary(
                current_test["test_suite_summary"],
                result,
            )

            update_suite_summary(
                suite_summary,
                result,
            )

            subtest_number += 1

    # Preserve the final RESULTS status.
    #
    # A component may already have produced a subtest, for example:
    #   Reserved Memory Map Compliance Test: PASSED
    #
    # The MRB check can then terminate with an ERROR followed by:
    #   RESULTS: FAILED
    #
    # Do not discard that terminal failure merely because another
    # component subtest already exists.
    if overall_result:
        existing_failed = (
            current_test["test_suite_summary"]["total_failed"] > 0
        )

        if overall_result == "FAILED" and not existing_failed:
            existing_descs = {
                sub["sub_Test_Description"]
                for sub in current_test["subtests"]
            }

            # If the reserved-memory result exists but the MRB result
            # was never emitted, attribute the terminal failure to MRB.
            if (
                "Reserved Memory Map Compliance Test" in existing_descs
                and "Memory Reservation Block Compliance Test"
                    not in existing_descs
            ):
                test_desc = "Memory Reservation Block Compliance Test"
                reason = ",".join(reason_lines_mrb or overall_errors)
            else:
                test_desc = "Reserved Memory Map Compliance Test"
                reason = ",".join(overall_errors)

            sub = create_subtest(
                subtest_number,
                test_desc,
                "FAILED",
                reason=reason,
            )

            current_test["subtests"].append(sub)

            update_suite_summary(
                current_test["test_suite_summary"],
                "FAILED",
            )

            update_suite_summary(
                suite_summary,
                "FAILED",
            )

            subtest_number += 1

        # Original early-exit fallback: no component result at all.
        elif not current_test["subtests"]:
            if overall_result == "WARNINGS":
                reason = ",".join(warning_lines)
            else:
                reason = ",".join(overall_errors)

            sub = create_subtest(
                subtest_number,
                "Reserved Memory Map Compliance Test",
                overall_result,
                reason=reason,
            )

            current_test["subtests"].append(sub)

            update_suite_summary(
                current_test["test_suite_summary"],
                overall_result,
            )

            update_suite_summary(
                suite_summary,
                overall_result,
            )
    else:
        reason = "; ".join(
            overall_errors + ["Incomplete log: final RESULTS line is missing"]
        )
        current_test["subtests"].append(create_subtest(
            subtest_number,
            "Reserved-memory log completion",
            "FAILED",
            reason=reason,
        ))
        update_suite_summary(current_test["test_suite_summary"], "FAILED")
        update_suite_summary(suite_summary, "FAILED")

    # Remove empty reason arrays
    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]

        for key in [
            "pass_reasons",
            "fail_reasons",
            "abort_reasons",
            "skip_reasons",
            "warning_reasons"
        ]:
            if not subres.get(key):
                subres.pop(key, None)

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }
def parse_dtb_alignment(log_data):
    test_suite_key = "dtb_alignment"
    mapping = test_suite_mapping[test_suite_key]
    test_desc="Devicetree Blob Alignment Validation" # the address needs to be aligned to 8 bytes, so the test is a single subtest

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    subtest_number = 1
    fail_reasons = ""
    pass_reasons = ""
    result = "FAILED"
    for line in log_data:
        line = line.strip()
        if line.startswith("ERROR:"):
            fail_reasons += line + "\n"
        if line.startswith("RESULT:"):
            result = line.split(":", 1)[1].strip() + "ED"
    if result == "PASSED":
        pass_reasons = "DTB alignment is verified to be aligned to 8 bytes"    
    sub = create_subtest(
           subtest_number,
           test_desc,
           result,
           reason=fail_reasons.strip() if fail_reasons else pass_reasons.strip()
          )

    current_test["subtests"].append(sub)

    update_suite_summary(
        current_test["test_suite_summary"],
        result
    )

    update_suite_summary(
        suite_summary,
        result
    )

    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]

        for key in [
            "pass_reasons",
            "fail_reasons",
            "abort_reasons",
            "skip_reasons",
            "warning_reasons"
        ]:
            if not subres.get(key):
                subres.pop(key, None)

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }

      
###############################################################################
# PSCI Checker Parse
###############################################################################
def parse_psci_logs(psci_log_path):
    test_suite_key = "psci_check"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0,
        "total_ignored": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],       # "PSCI"
        "Test_suite_description": mapping["Test_suite_description"],  # "PSCI version check"
        "Test_case": test_suite_key,                         # "psci_check"
        "Test_case_description": mapping["Test_case_description"],  # "PSCI compliance"
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    # If file not found, return so that it is treated as failure
    if not os.path.isfile(psci_log_path):
        sys.exit(1)

    # Read lines
    with open(psci_log_path, 'r') as f:
        lines = f.readlines()

    version_pattern = re.compile(r'psci:\s+PSCIv([\d\.]+)\s+detected in firmware\.', re.IGNORECASE)
    version_found = None
    for line in lines:
        match = version_pattern.search(line.strip())
        if match:
            version_found = match.group(1)
            break

    # Subtest description now is "PSCI version checker(1.0 or above)"
    subtest_desc = "PSCI version checker(1.0 or above)"

    if version_found:
        try:
            val = float(version_found)
            if val >= 1.0:
                status = "PASSED"
                reason = f"PSCI version {version_found} >= 1.0"
            else:
                # Below 1.0 => FAIL
                status = "FAILED"
                reason = f"PSCI version {version_found} < 1.0"
        except ValueError:
            # Invalid format => FAILED
            status = "FAILED"
            reason = f"Invalid PSCI version format: {version_found}"
    else:
        # PSCI is recommened, as for cases where psci is not supported no psci version will come
        # treat that case as not run and failure
        sys.exit(1)

    sub = create_subtest(1, subtest_desc, status, reason)
    current_test["subtests"].append(sub)
    current_test["test_suite_summary"][f"total_{status.lower()}"] += 1
    suite_summary[f"total_{status.lower()}"] += 1

    # Cleanup reason arrays
    for s in current_test["subtests"]:
        subres = s["sub_test_result"]
        for key_list in ["pass_reasons", "fail_reasons", "abort_reasons", "skip_reasons", "warning_reasons"]:
            if not subres[key_list]:
                del subres[key_list]

    return {"test_results": [current_test], "suite_summary": current_test["test_suite_summary"]}

def extract_smbios_block(lines):
    """
    Extract the SmbiosTable test block from a full SCT Summary.log.

    Strategy:
      1. Find the first line that mentions "SmbiosTable".
      2. Walk backwards to include the surrounding ACS/BBR header.
      3. Walk forwards until the next "Arm ACS Version" (start of next test) or EOF.
    """
    n = len(lines)
    smbios_idx = None

    # 1) Find first "SmbiosTable" occurrence
    for i, line in enumerate(lines):
        if "SmbiosTable" in line:
            smbios_idx = i
            break

    if smbios_idx is None:
        return []

    # 2) Find block start (go back to the ACS header if present)
    start = 0
    for j in range(smbios_idx - 1, -1, -1):
        if "Arm ACS Version" in lines[j]:
            start = j
            break
        if "BBR ACS" in lines[j]:
            start = j
            break

    # 3) Find block end (next Arm ACS header = next test)
    end = n
    for k in range(smbios_idx + 1, n):
        if "Arm ACS Version" in lines[k]:
            end = k
            break

    return lines[start:end]


def parse_smbios_log(log_data):
    """
    Parse SMBIOS table test from SCT summary.log format.
    """

    test_suite_key = "smbios"
    mapping = test_suite_mapping[test_suite_key]

    # suite summary template
    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0,
        "total_ignored": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": "",                         # will fill from log: "SmbiosTable"
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    # -------------------------------
    # Extract test case name
    # e.g. "BBR ACS ... SmbiosTable"
    # -------------------------------
    for i, line in enumerate(log_data):
        if "BBR ACS" in line and i + 1 < len(log_data):
            current_test["Test_case"] = log_data[i+1].strip()
            break

    # -------------------------------
    # Extract description ("Checks that SMBIOS3 table is provided by UEFI.")
    # -------------------------------
    description = ""
    start = False
    for line in log_data:
        if "Test Configuration" in line:
            start = True
            continue
        if start and line.strip() and not line.startswith("---"):
            description = line.strip()
            break

    # -------------------------------
    # Extract subtest GUID + PASS/FAIL
    # Pattern:
    #   SmbiosTable -- FAILURE
    #   <guid>
    # -------------------------------
    guid = ""
    result = "FAILED"
    reason = ""

    for i, line in enumerate(log_data):
        m = re.search(r'--\s*(PASS|FAILURE|FAIL|WARNING)', line, re.IGNORECASE)
        if m:
            raw = m.group(1).upper()
            if raw == "PASS":
                result = "PASSED"
            else:
                result = "FAILED"

            # GUID on next line
            if i + 1 < len(log_data):
                guid = log_data[i+1].strip()

            # Reason on next-next line
            if i + 2 < len(log_data):
                reason_line = log_data[i+2].strip()
                if ":" in reason_line:
                    reason = reason_line.split(":", 1)[-1].strip()
            break

    # -------------------------------
    # Create subtest JSON entry
    # -------------------------------
    subtest = {
        "sub_Test_Number": str(guid),
        "sub_Test_Description": description,
        "sub_test_result": {
            "PASSED": 1 if result == "PASSED" else 0,
            "FAILED": 1 if result == "FAILED" else 0,
            "FAILED_WITH_WAIVER": 0,
            "ABORTED": 0,
            "SKIPPED": 0,
            "WARNINGS": 0,
            "pass_reasons": [reason] if result == "PASSED" and reason else [],
            "fail_reasons": [reason] if result == "FAILED" and reason else [],
            "abort_reasons": [],
            "skip_reasons": [],
            "warning_reasons": [],
            "waiver_reason": ""
        }
    }

    current_test["subtests"].append(subtest)

    status_key = "total_passed" if result == "PASSED" else "total_failed"
    current_test["test_suite_summary"][status_key] += 1
    suite_summary[status_key] += 1

    # Remove empty arrays like other parsers
    for k in ["pass_reasons", "fail_reasons", "abort_reasons", "skip_reasons", "warning_reasons"]:
        if not subtest["sub_test_result"][k]:
            del subtest["sub_test_result"][k]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }


def parse_network_boot_log(log_data):
    """
    Parse network boot test logs.
    Expected format:
        [INFO] network_boot_checks
        <timestamp>
        Image URL: PASSED (URL Found: http://...)
        EFI System Partition (ESP): PASSED (detected ESP on the system)
        ...
        Network_Boot_Result: PASSED
    """
    test_suite_key = "network_boot"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": test_suite_key,
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }

    subtest_number = 1

    for line in log_data:
        line = line.strip()

        # Skip header and timestamp lines
        if line.startswith("[INFO]") or not line or re.match(r'^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+\w+\s+\d+', line):
            continue

        # Skip the final result line
        if "Network_Boot_Result:" in line:
            continue

        # Parse test lines with explicit status: "Test Name: PASSED/FAILED (reason)"
        match_explicit = re.match(r'^([^:]+):\s*(PASSED|FAILED)\s*(?:\((.+)\))?$', line)
        if match_explicit:
            test_name = match_explicit.group(1).strip()
            status = match_explicit.group(2).strip()
            reason = match_explicit.group(3).strip() if match_explicit.group(3) else ""

            # Create subtest with reason lists to match other parsers
            subtest = {
                "sub_Test_Number": str(subtest_number),
                "sub_Test_Description": test_name,
                "sub_test_result": {
                    "PASSED": 1 if status == "PASSED" else 0,
                    "FAILED": 1 if status == "FAILED" else 0,
                    "FAILED_WITH_WAIVER": 0,
                    "ABORTED": 0,
                    "SKIPPED": 0,
                    "WARNINGS": 0,
                    "waiver_reason": ""
                }
            }

            # Add reason as list to keep downstream waiver logic consistent
            if reason:
                if status == "PASSED":
                    subtest["sub_test_result"]["pass_reasons"] = [reason]
                elif status == "FAILED":
                    subtest["sub_test_result"]["fail_reasons"] = [reason]

            current_test["subtests"].append(subtest)
            current_test["test_suite_summary"][f"total_{status.lower()}"] += 1
            suite_summary[f"total_{status.lower()}"] += 1
            subtest_number += 1

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }

def parse_runtime_dev_map_conflict(log_data):
    """
    Parse runtime device mapping conflict test.
    Expected format:
        [INFO] ...
        [RESULTS] ...
    """
    test_suite_key = "runtime_dev_mapping"
    mapping = test_suite_mapping[test_suite_key]

    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0
    }

    current_test = {
        "Test_suite": mapping["Test_suite"],
        "Test_suite_description": mapping["Test_suite_description"],
        "Test_case": "Runtime device mapping conflict test",
        "Test_case_description": mapping["Test_case_description"],
        "subtests": [],
        "test_suite_summary": suite_summary.copy()
    }


    subtest_number = 1
    test_desc = "Testing Runtime Device Mapping Conflict Test"
    test_info_lines = []
    result = "FAILED"   # default if RESULTS not found
    found_results = False

    for line in log_data:
        s = line.strip()
        if not s:
            continue

        if s.startswith("DEBUG:"):
            test_info_lines.append(s[len("DEBUG:"):].strip())
            continue

        if s.startswith("RESULTS:"):
            found_results = True
            result = s[len("RESULTS:"):].strip().upper()
            break

    if not found_results:
        test_info_lines.append("RESULTS line not found in log")

    sub = create_subtest(subtest_number, test_desc, result, reason=test_info_lines)
    current_test["subtests"].append(sub)
    update_suite_summary(current_test["test_suite_summary"], result)
    suite_summary[f"total_{result.lower()}"] += 1
    subtest_number += 1

    # >>> REMOVE EMPTY REASON ARRAYS <<<
    for subtest in current_test["subtests"]:
        subres = subtest["sub_test_result"]
        if not subres["pass_reasons"]:
            del subres["pass_reasons"]
        if not subres["fail_reasons"]:
            del subres["fail_reasons"]
        if not subres["abort_reasons"]:
            del subres["abort_reasons"]
        if not subres["skip_reasons"]:
           del subres["skip_reasons"]
        if not subres["warning_reasons"]:
            del subres["warning_reasons"]

    return {
        "test_results": [current_test],
        "suite_summary": suite_summary
    }


PCIE_OPTION_ROM_BANNER = re.compile(
    r'^\s*PcieOptionRomArchAudit:\s*',
    re.IGNORECASE | re.MULTILINE,
)
PCIE_OPTION_ROM_FOUND = re.compile(
    r'Scanned\s+\d+\s+EFI_PCI_IO\s+handles\s+and\s+found\s+(\d+)\s+'
    r'PCIe\s+devices\s+with\s+Option\s+ROM\s+images\s*:',
    re.IGNORECASE,
)
PCIE_OPTION_ROM_TOTAL = re.compile(
    r'^\s*PCIe\s+devices\s+with\s+ROM\s*:\s*(\d+)\s*$',
    re.IGNORECASE,
)
PCIE_OPTION_ROM_NON_COMPLIANT = re.compile(
    r'^\s*Non-compliant\s+devices\s*:\s*(\d+)\s*$',
    re.IGNORECASE,
)


def _single_pcie_count(lines, pattern, field_name):
    """Return one required non-negative PCIe audit count."""
    matches = [int(match.group(1)) for line in lines if (match := pattern.search(line))]
    if len(matches) != 1:
        raise ValueError(
            f"PcieOptionRomArchAudit record must contain exactly one {field_name}; "
            f"found {len(matches)}."
        )
    return matches[0]


def _remove_empty_reason_lists(subtest):
    result = subtest["sub_test_result"]
    for key in (
        "pass_reasons",
        "fail_reasons",
        "abort_reasons",
        "skip_reasons",
        "warning_reasons",
    ):
        if not result.get(key):
            result.pop(key, None)


def parse_pcie_option_rom_arch_audit_log(log_data):
    """Parse one or more complete PcieOptionRomArchAudit result records."""
    clean_lines = [re.sub(ansi_escape, "", line).rstrip("\r\n") for line in log_data]
    record_starts = [
        index for index, line in enumerate(clean_lines) if PCIE_OPTION_ROM_BANNER.match(line)
    ]
    if not record_starts:
        raise ValueError("PcieOptionRomArchAudit record banner was not found.")

    records = []
    for index, start in enumerate(record_starts):
        end = record_starts[index + 1] if index + 1 < len(record_starts) else len(clean_lines)
        records.append(clean_lines[start:end])

    mapping = test_suite_mapping["pcie_option_rom_arch_audit"]
    suite_summary = {
        "total_passed": 0,
        "total_failed": 0,
        "total_skipped": 0,
        "total_aborted": 0,
        "total_warnings": 0,
        "total_failed_with_waiver": 0,
    }
    test_results = []

    for record in records:
        devices_with_rom = _single_pcie_count(
            record,
            PCIE_OPTION_ROM_FOUND,
            "'Scanned ... found <count> ... Option ROM images' line",
        )
        non_compliant = _single_pcie_count(
            record,
            PCIE_OPTION_ROM_NON_COMPLIANT,
            "'Non-compliant devices' line",
        )

        total_matches = [
            int(match.group(1))
            for line in record
            if (match := PCIE_OPTION_ROM_TOTAL.match(line))
        ]
        if len(total_matches) > 1:
            raise ValueError(
                "PcieOptionRomArchAudit record contains duplicate "
                "'PCIe devices with ROM' totals."
            )
        if total_matches and total_matches[0] != devices_with_rom:
            raise ValueError(
                "PcieOptionRomArchAudit device counts disagree: "
                f"scan found {devices_with_rom}, summary reports {total_matches[0]}."
            )
        if non_compliant > devices_with_rom:
            raise ValueError(
                "PcieOptionRomArchAudit non-compliant device count cannot exceed "
                f"devices with Option ROM ({non_compliant} > {devices_with_rom})."
            )

        if devices_with_rom == 0:
            overall_status = "SKIPPED"
            reason = (
                "No PCIe devices with Option ROM images were found; "
                "architecture compliance check is not applicable."
            )
        elif non_compliant == 0:
            overall_status = "PASSED"
            reason = (
                "All PCIe devices containing UEFI driver images include "
                "an AARCH64 UEFI driver."
            )
        else:
            overall_status = "FAILED"
            reason = (
                "One or more PCIe devices contain UEFI driver images but "
                "do not include an AARCH64 UEFI driver."
            )
        compliance_subtest = create_subtest(
            1,
            "PCIe Option ROM UEFI driver architecture compliance",
            overall_status,
            reason,
        )
        entry_summary = {key: 0 for key in suite_summary}
        update_suite_summary(entry_summary, overall_status)
        update_suite_summary(suite_summary, overall_status)

        _remove_empty_reason_lists(compliance_subtest)

        test_results.append({
            "Test_suite": mapping["Test_suite"],
            "Test_suite_description": mapping["Test_suite_description"],
            "Test_case": "pcie_option_rom_arch_audit",
            "Test_case_description": mapping["Test_case_description"],
            "test_result": overall_status,
            "subtests": [compliance_subtest],
            "test_suite_summary": entry_summary,
        })

    return {"test_results": test_results, "suite_summary": suite_summary}


FFA_BANNER = "Running EBBR FF-A Version Compatibility Test"
FFA_REASONS = {
    "PASSED": {"COMPATIBLE_VERSION"},
    "FAILED": {"INCOMPATIBLE_MAJOR_VERSION", "INCOMPATIBLE_MINOR_VERSION",
               "VERSION_NOT_SUPPORTED", "ACCESS_DENIED", "INVALID_RESPONSE"},
    "INCONCLUSIVE": {"IMPLEMENTATION_NOT_CONFIRMED", "IMPLEMENTATION_ABSENT",
                     "FDT_NOT_AVAILABLE", "CONDUIT_UNAVAILABLE", "EXCEPTION_LEVEL_UNSUITABLE"},
}


def parse_ffa_log(log_content):
    """Require one complete execution of the only supported check, FFA001."""
    if log_content.count(FFA_BANNER) != 1:
        raise ValueError("Expected exactly one FF-A version test execution.")
    checks = re.findall(r"^[ \t]*(?:\[[^\]\n]+\][ \t]*)?FFA\d+.*$", log_content, re.M)
    reasons = re.findall(r"^FFA_REASON: (.*)$", log_content, re.M)
    counts = re.findall(r"^Tests passed: (\d+); failed: (\d+); inconclusive: (\d+)$", log_content, re.M)
    outcomes = re.findall(r"^FFA_RESULT: (.*)$", log_content, re.M)
    if not len(checks) == len(reasons) == len(counts) == len(outcomes) == 1:
        raise ValueError("Incomplete or duplicate FF-A version test results.")
    check = re.fullmatch(r"\[(\w+)\] FFA001: (.+)", checks[0].strip())
    if not check or check[1] not in FFA_REASONS:
        raise ValueError("Unsupported FF-A test record.")
    outcome, message = check.groups()
    if reasons[0] not in FFA_REASONS[outcome]:
        raise ValueError("FFA_REASON disagrees with FFA001.")
    expected = tuple(int(outcome == key) for key in ("PASSED", "FAILED", "INCONCLUSIVE"))
    if outcomes[0] != outcome or tuple(map(int, counts[0])) != expected:
        raise ValueError("FF-A summary disagrees with FFA001.")

    mapping = test_suite_mapping["ffa"]
    status = "SKIPPED" if outcome == "INCONCLUSIVE" else outcome
    reason = f"{message} ({reasons[0]})"
    if outcome == "INCONCLUSIVE":
        reason = f"{outcome}: {reason}"
    subtest = create_subtest("FFA001", mapping["Test_case_description"], status, reason)
    _remove_empty_reason_lists(subtest)
    summary = {
        "total_passed": 0, "total_failed": 0, "total_skipped": 0,
        "total_aborted": 0, "total_warnings": 0, "total_failed_with_waiver": 0,
    }
    update_suite_summary(summary, status)
    result = {
        **mapping,
        "Test_case": "ffa",
        "test_result": status,
        "subtests": [subtest],
        "test_suite_summary": summary.copy(),
    }
    return {"test_results": [result], "suite_summary": summary}


def parse_single_log(log_file_path):
    # Try UTF-8 → fallback to UTF-16 → fallback to binary-safe ignore
    try:
        with open(log_file_path, 'r', encoding='utf-8') as f:
            log_data = f.readlines()
    except UnicodeDecodeError:
        try:
            with open(log_file_path, 'r', encoding='utf-16') as f:
                log_data = f.readlines()
        except UnicodeDecodeError:
            # As last fallback, ignore undecodable bytes
            with open(log_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                log_data = f.readlines()

    log_content = ''.join(log_data)
    name = os.path.basename(log_file_path).lower()

    if PCIE_OPTION_ROM_BANNER.search(log_content):
        return parse_pcie_option_rom_arch_audit_log(log_data)
    elif re.search(r'selftests: dt: test_unprobed_devices.sh', log_content):
        return parse_dt_kselftest_log(log_data)
    elif ('dt-validate' in name
            or re.search(r'DeviceTree bindings of Linux kernel version', log_content, re.I)):
        return parse_dt_validate_log(log_data)
    elif re.search(r'Running Networking Checks', log_content):
        return parse_ethtool_test_log(log_data)
    elif re.search(r'Read block devices tool', log_content):
        return parse_read_write_check_blk_devices_log(log_data)
    elif re.search(r'Spin-table checker started', log_content, re.IGNORECASE):
        return parse_spin_table_check(log_data)
    elif "SmbiosTable" in log_content:
        smbios_block = extract_smbios_block(log_data)
        return parse_smbios_log(smbios_block)
    elif "network_boot_checks" in log_content or "Network_Boot_Result:" in log_content:
        return parse_network_boot_log(log_data)
    elif re.search(r'Testing Runtime Device Mapping Conflict Test', log_content):
        return parse_runtime_dev_map_conflict(log_data)
    elif re.search(r'Testing Devicetree Reserved Memory Map Compliance Test', log_content):
        return  parse_resv_mem_map(log_data)
    elif re.search(r'Starting DTB alignment test', log_content):
        return parse_dtb_alignment(log_data)
    elif FFA_BANNER in log_content:
        return parse_ffa_log(log_content)
    else:
        raise ValueError("Unknown or unsupported standalone log format.")

if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 2:
        # Single log usage
        log_file, output_json = args
        try:
            result = parse_single_log(log_file)
        except ValueError as ve:
            print(f"Error: {ve}")
            sys.exit(1)
        with open(output_json, 'w') as out:
            json.dump(result, out, indent=4)
        sys.exit(0)

    elif len(args) == 5 and args[0].lower() == "capsule_update":
        # Capsule update usage
        _, update_log, on_disk_log, test_results_log, output_json = args
        result = parse_capsule_update_logs(update_log, on_disk_log, test_results_log)
        with open(output_json, 'w') as out:
            json.dump(result, out, indent=4)
        sys.exit(0)

    # PSCI check usage
    elif len(args) == 3 and args[0].lower() == "psci_check":
        # logs_to_json.py psci_check <psci_log> <output_json>
        _, psci_log, output_json = args
        result = parse_psci_logs(psci_log)
        if result is None or result == {}:
            print("Invalid PSCI log, skipping JSON dump.")
        else:
            with open(output_json, 'w') as out:
                json.dump(result, out, indent=4)
        sys.exit(0)
    else:
        print("Usage:")
        print("  1) Single log:      python3 logs_to_json.py <path_to_log> <output_JSON>")
        print("  2) Capsule update:  python3 logs_to_json.py capsule_update <update_log> <on_disk_log> <test_results_log> <output_JSON>")
        print("  3) PSCI check:      python3 logs_to_json.py psci_check <psci_kernel.log> <output_JSON>")
        sys.exit(1)
