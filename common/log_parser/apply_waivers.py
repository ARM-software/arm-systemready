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

"""Apply waiver files to parsed ACS JSON results."""

import json
import re
import argparse

def clean_description(desc):
    """Normalize a description string for older description-based waiver matching."""
    desc = desc.strip().lower()
    desc = re.sub(r'\s+', ' ', desc)  # Replace multiple spaces with a single space
    desc = re.sub(r'[^\w\s-]', '', desc)  # Remove special characters except hyphens
    return desc

def _as_list(value):
    """Return a value as a list so callers can handle one or many entries."""
    if value is None:
        return []
    return value if isinstance(value, list) else [value]

# New BSA/SBSA JSON no longer needs a separate sub_Rule_ID field. When only
# sub_Test_Number is present, the rule id is the text before the first ':'.
def _rule_id_from_test_number(test_number):
    """Extract the rule id from a visible test number such as 'ITS_04 : 1535'."""
    if not isinstance(test_number, str):
        return ''
    return test_number.split(':', 1)[0].strip()

def _subtest_rule_id(subtest):
    """Return the best available rule id for old and new subtest JSON."""
    return subtest.get('sub_Rule_ID') or _rule_id_from_test_number(subtest.get('sub_Test_Number'))

# Walk waiver input and parser output the same way. Both "SubTests" from waiver
# files and "subtests" from parsed JSON can now contain children at any depth.
def _iter_nested_subtests(subtests):
    """Yield every subtest from a recursive subtest tree."""
    for subtest in subtests or []:
        yield subtest
        yield from _iter_nested_subtests(
            subtest.get('subtests', []) or subtest.get('SubTests', [])
        )

def _is_failed_result(result):
    """Return True when a result string represents any failed status."""
    if not isinstance(result, str):
        return False
    result_upper = result.upper()
    return 'FAILED' in result_upper or 'FAILURE' in result_upper or 'FAIL' in result_upper

def _has_waiver_result(result):
    """Return True when a result string is already marked with waiver status."""
    return isinstance(result, str) and 'WITH WAIVER' in result.upper()

def _append_waiver_to_result(result):
    """Add the waiver suffix once to an existing result string."""
    if not isinstance(result, str) or _has_waiver_result(result):
        return result
    return result + ' (WITH WAIVER)'

# BSA/SBSA use Test_result, while some older parsers use test_result. Keep the
# marking in one place so suite/testsuite/testcase waivers behave consistently.
def _mark_failed_case_waived(testcase, reason):
    """Mark a failed testcase as waived when it is not already waived."""
    result_key = 'Test_result' if 'Test_result' in testcase else 'test_result'
    test_result = testcase.get(result_key, '')
    if _is_failed_result(test_result) and not _has_waiver_result(test_result):
        testcase[result_key] = _append_waiver_to_result(test_result)
        testcase['waiver_reason'] = reason
        summary = testcase.get('Test_case_summary')
        if isinstance(summary, dict) and summary.get('Failed', 0) > 0:
            summary['Total_failed_with_waiver'] = (
                summary.get('Total_failed_with_waiver', 0) + summary['Failed']
            )
            summary['Failed'] = 0
        return True
    return False

# Suite, testsuite, and testcase waivers apply to the whole failed branch. Mark
# every failed nested child so HTML and JSON show the waiver at the exact rule.
def _mark_failed_subtests_waived(subtests, reason):
    """Mark every failed subtest in a nested branch as waived."""
    marked = False
    for subtest in _iter_nested_subtests(subtests):
        sub_result = subtest.get('sub_test_result')
        if _is_failed_result(sub_result) and not _has_waiver_result(sub_result):
            subtest['sub_test_result'] = _append_waiver_to_result(sub_result)
            subtest['waiver_reason'] = reason
            marked = True
    return marked

# If a failed parent only contains waived failed children, mark that parent as
# failed-with-waiver too. Passing/skipped/not-implemented children do not block
# this because they are not unwaived failures.
def _propagate_nested_bsa_waivers(testcase):
    """Move waiver state upward through failed BSA/SBSA nested parents."""
    def propagate_subtest(subtest):
        """Return failed, unwaived failed, and waived failed state for one branch."""
        child_has_failed = False
        child_has_unwaived_failed = False
        child_has_waived_failed = False

        for child in subtest.get('subtests', []) or []:
            child_failed, child_unwaived, child_waived = propagate_subtest(child)
            child_has_failed = child_has_failed or child_failed
            child_has_unwaived_failed = child_has_unwaived_failed or child_unwaived
            child_has_waived_failed = child_has_waived_failed or child_waived

        result = subtest.get('sub_test_result', '')
        is_failed = _is_failed_result(result)
        has_waiver = _has_waiver_result(result)

        if (
            is_failed
            and not has_waiver
            and subtest.get('subtests')
            and child_has_waived_failed
            and not child_has_unwaived_failed
        ):
            subtest['sub_test_result'] = _append_waiver_to_result(result)
            subtest.setdefault('waiver_reason', 'All failed nested subtests were waived.')
            has_waiver = True

        return (
            is_failed or child_has_failed,
            (is_failed and not has_waiver) or child_has_unwaived_failed,
            (is_failed and has_waiver) or child_has_waived_failed
        )

    has_failed = False
    has_unwaived_failed = False
    has_waived_failed = False

    for subtest in testcase.get('subtests', []) or []:
        sub_failed, sub_unwaived, sub_waived = propagate_subtest(subtest)
        has_failed = has_failed or sub_failed
        has_unwaived_failed = has_unwaived_failed or sub_unwaived
        has_waived_failed = has_waived_failed or sub_waived

    test_result = testcase.get('Test_result', testcase.get('test_result', ''))
    if (
        _is_failed_result(test_result)
        and not _has_waiver_result(test_result)
        and has_failed
        and has_waived_failed
        and not has_unwaived_failed
    ):
        _mark_failed_case_waived(
            testcase,
            'All failed nested subtests were waived.'
        )


def _propagate_standalone_waiver(test_suite_entry):
    """Mark an explicit standalone result waived when all failures are waived."""
    test_result = test_suite_entry.get('test_result')
    if not _is_failed_result(test_result) or _has_waiver_result(test_result):
        return

    has_unwaived_failure = False
    has_waived_failure = False
    for subtest in _iter_nested_subtests(test_suite_entry.get('subtests', [])):
        subtest_result = subtest.get('sub_test_result')
        if isinstance(subtest_result, dict):
            has_unwaived_failure |= subtest_result.get('FAILED', 0) > 0
            has_waived_failure |= subtest_result.get('FAILED_WITH_WAIVER', 0) > 0
        elif _is_failed_result(subtest_result):
            if _has_waiver_result(subtest_result):
                has_waived_failure = True
            else:
                has_unwaived_failure = True

    if has_waived_failure and not has_unwaived_failure:
        test_suite_entry['test_result'] = _append_waiver_to_result(test_result)


def load_waivers(waiver_data, suite_name):
    """Collect waiver entries by scope for the requested suite."""
    suite_level_waivers = []
    testsuite_level_waivers = []
    subsuite_level_waivers = []  # Added for SubSuite-level waivers
    testcase_level_waivers = []  # Added for Test_case-level waivers
    subtest_level_waivers = []

    for suite in waiver_data.get('Suites', []):
        if suite.get('Suite') == suite_name:
            # Check for suite-level waiver
            if 'Reason' in suite and suite['Reason']:
                suite_level_waivers.append({'Reason': suite['Reason']})
            # No error if suite-level waiver is not intended

            # Iterate through TestSuites
            for test_suite in suite.get('TestSuites', []):
                # Attempt to extract TestSuite name
                test_suite_name = test_suite.get('TestSuite')

                # If TestSuite name is not present, attempt to extract from TestCase
                if not test_suite_name:
                    test_case = test_suite.get('TestCase') or test_suite.get('SubSuite', {}).get('TestCase')
                    if isinstance(test_case, str):
                        test_suite_name = test_case
                    elif isinstance(test_case, dict):
                        # If TestCase is a dict, TestSuite name is ambiguous; skip TestSuite-level waiver
                        test_suite_name = None

                # Check for TestSuite-level waiver
                if test_suite_name:
                    if 'Reason' in test_suite and test_suite['Reason']:
                        testsuite_level_waivers.append({'TestSuite': test_suite_name, 'Reason': test_suite['Reason']})
                    elif 'Reason' in test_suite and not test_suite['Reason']:
                        if verbose:
                            print(f"ERROR: Waiver for TestSuite '{test_suite_name}' is missing 'Reason'. Skipping TestSuite-level waiver.")

                # For BSA/SBSA: also load Test_case level waivers within TestSuites
                if suite_name.upper() in ['BSA', 'SBSA', 'VBSA']:
                    if 'TestCases' in test_suite:
                        for testcase_entry in test_suite['TestCases']:
                            testcase_name = testcase_entry.get('Test_case')
                            reason = testcase_entry.get('Reason')
                            if testcase_name and reason:
                                testcase_level_waivers.append({'Test_case': testcase_name, 'Reason': reason})
                            elif testcase_name and not reason:
                                if verbose:
                                    print(f"ERROR: Waiver for Test_case '{testcase_name}' is missing 'Reason'. Skipping Test_case-level waiver.")

                            # Also load SubTest-level waivers for this testcase
                            if 'SubTests' in testcase_entry:
                                # Nested waiver entries are flattened here, but
                                # each entry still keeps its testcase scope.
                                for subtest_entry in _iter_nested_subtests(testcase_entry['SubTests']):
                                    subtest_id = subtest_entry.get('sub_Rule_ID')
                                    subtest_number = subtest_entry.get('sub_Test_Number')
                                    subtest_path = subtest_entry.get('sub_Test_Path')
                                    subtest_desc = subtest_entry.get('sub_Test_Description')
                                    subtest_reason = subtest_entry.get('Reason')
                                    if (subtest_id or subtest_number or subtest_path or subtest_desc) and subtest_reason:
                                        subtest_level_waivers.append({
                                            'Test_case': testcase_name,
                                            'sub_Rule_ID': subtest_id,
                                            'sub_Test_Number': subtest_number,
                                            'sub_Test_Path': subtest_path,
                                            'sub_Test_Description': subtest_desc,
                                            'Reason': subtest_reason
                                        })
                                    elif (subtest_id or subtest_number or subtest_path or subtest_desc) and not subtest_reason:
                                        if verbose:
                                            subtest_key = subtest_path or subtest_number or subtest_id or subtest_desc
                                            print(f"ERROR: Waiver for SubTest '{subtest_key}' under Test_case '{testcase_name}' is missing 'Reason'. Skipping SubTest-level waiver.")
                if suite_name.upper() == 'SCMI':
                    if 'TestCases' in test_suite:
                        for testcase_entry in test_suite['TestCases']:
                            testcase_name = testcase_entry.get('Test_case')
                            reason = testcase_entry.get('Reason')
                            if testcase_name and reason:
                                testcase_level_waivers.append({'Test_case': testcase_name, 'Reason': reason})
                            elif testcase_name and not reason:
                                if verbose:
                                    print(f"ERROR: Waiver for Test_case '{testcase_name}' is missing 'Reason'. Skipping Test_case-level waiver.")

                # Include 'BBSR-SCT' and 'BBSR-FWTS' suites
                # Only load SubSuite and Test_case waivers if the suite is 'SCT', 'STANDALONE', 'BBSR-SCT', or 'BBSR-FWTS'
                if suite_name.upper() in ['SCT', 'STANDALONE', 'BBSR-SCT', 'BBSR-FWTS', 'BBSR-TPM','PFDI']:
                    # Check for SubSuite-level waiver
                    if 'SubSuite' in test_suite:
                        subsuite = test_suite['SubSuite']
                        if isinstance(subsuite, dict):
                            subsuite_name = subsuite.get('SubSuite')
                            reason = subsuite.get('Reason')
                            if subsuite_name and reason:
                                subsuite_level_waivers.append({'SubSuite': subsuite_name, 'Reason': reason})
                            elif subsuite_name and not reason:
                                if verbose:
                                    print(f"ERROR: Waiver for SubSuite '{subsuite_name}' is missing 'Reason'. Skipping SubSuite-level waiver.")
                        elif isinstance(subsuite, str):
                            # If SubSuite is a string, it's ambiguous; skip
                            if verbose:
                                print(f"ERROR: SubSuite waiver entry for '{subsuite}' lacks 'Reason'. Skipping.")

                    # Check for Test_case-level waiver
                    if 'TestCase' in test_suite:
                        testcase = test_suite['TestCase']
                        if isinstance(testcase, dict):
                            testcase_name = testcase.get('Test_case')
                            reason = testcase.get('Reason')
                            if testcase_name and reason:
                                testcase_level_waivers.append({'Test_case': testcase_name, 'Reason': reason})
                            elif testcase_name and not reason:
                                if verbose:
                                    print(f"ERROR: Waiver for Test_case '{testcase_name}' is missing 'Reason'. Skipping Test_case-level waiver.")
                        elif isinstance(testcase, str):
                            # If Test_case is a string, it's ambiguous; skip
                            if verbose:
                                print(f"ERROR: Test_case waiver entry for '{testcase}' lacks 'Reason'. Skipping.")

                # Collect SubTest-level waivers
                subtests = test_suite.get('TestCase', {}).get('SubTests', []) or test_suite.get('SubSuite', {}).get('TestCase', {}).get('SubTests', [])
                for subtest in _iter_nested_subtests(subtests):
                    if 'Reason' not in subtest or not subtest['Reason']:
                        subtest_id_or_desc = subtest.get('SubTestID') or subtest.get('sub_Test_Description') or 'Unknown'
                        if verbose:
                            print(f"ERROR: SubTest waiver '{subtest_id_or_desc}' is missing 'Reason'. Skipping subtest-level waiver.")
                        continue
                    subtest_level_waivers.append(subtest)

                # SBMR: additionally load SubSuite/TestCase level waivers without changing the original condition
                if suite_name.upper() == 'SBMR':
                    # TestCase-level
                    if 'TestCase' in test_suite:
                        testcase = test_suite['TestCase']
                        if isinstance(testcase, dict):
                            testcase_name = testcase.get('Test_case')
                            reason = testcase.get('Reason')
                            if testcase_name and reason:
                                testcase_level_waivers.append({'Test_case': testcase_name, 'Reason': reason})
                    # SubSuite-level (SBMR does not really use SubSuite, but accept if present)
                    if 'SubSuite' in test_suite:
                        subsuite = test_suite['SubSuite']
                        if isinstance(subsuite, dict):
                            subsuite_name = subsuite.get('SubSuite')
                            reason = subsuite.get('Reason')
                            if subsuite_name and reason:
                                subsuite_level_waivers.append({'SubSuite': subsuite_name, 'Reason': reason})

            break  # Found the suite, no need to continue

    return suite_level_waivers, testsuite_level_waivers, subsuite_level_waivers, testcase_level_waivers, subtest_level_waivers

def apply_suite_level_waivers(test_suite_entry, suite_waivers):
    """Apply suite-level waivers to failed results below a suite."""
    # Apply waivers to all applicable failed subtests in the suite
    for waiver in suite_waivers:
        reason = waiver['Reason']

        # Apply to testcases (BSA/SBSA/SCMI)
        for testcase in test_suite_entry.get('testcases', []):
            if _mark_failed_case_waived(testcase, reason):
                _mark_failed_subtests_waived(testcase.get('subtests', []), reason)
                if verbose:
                    print(f"Suite-level waiver applied to testcase '{testcase.get('Test_case')}' with reason: {reason}")

        # For other structures: apply to subtests
        for subtest in test_suite_entry.get('subtests', []):
            sub_test_result = subtest.get('sub_test_result')

            # Apply waiver only if the test has failed
            if isinstance(sub_test_result, dict):
                if sub_test_result.get('FAILED', 0) > 0:
                    sub_test_result['FAILED'] -= 1
                    sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                    # Insert waiver_reason inside sub_test_result
                    sub_test_result['waiver_reason'] = reason
                    existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                    updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                    sub_test_result['fail_reasons'] = updated_fail_reasons
                    if verbose:
                        print(f"Suite-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with reason: {reason}")
            elif isinstance(sub_test_result, str):
                if 'FAILED' in sub_test_result.upper() or 'FAILURE' in sub_test_result.upper():
                    if '(WITH WAIVER)' not in sub_test_result.upper():
                        subtest['sub_test_result'] += ' (WITH WAIVER)'
                        subtest['waiver_reason'] = reason
                        if verbose:
                            print(f"Suite-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with reason: {reason}")

    # SBMR: also apply to nested Test_cases -> subtests
    if test_suite_entry.get('Test_cases') and suite_waivers:
        for waiver in suite_waivers:
            reason = waiver['Reason']
            for case in test_suite_entry.get('Test_cases', []) or []:
                for subtest in case.get('subtests', []) or []:
                    sub_test_result = subtest.get('sub_test_result')
                    if isinstance(sub_test_result, dict):
                        if sub_test_result.get('FAILED', 0) > 0:
                            sub_test_result['FAILED'] -= 1
                            sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                            sub_test_result['waiver_reason'] = reason
                            existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                            updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                            sub_test_result['fail_reasons'] = updated_fail_reasons
                    elif isinstance(sub_test_result, str):
                        result_upper = sub_test_result.upper()
                        if 'FAILED' in result_upper or 'FAILURE' in result_upper or 'FAIL' in result_upper:
                            if '(WITH WAIVER)' not in result_upper:
                                subtest['sub_test_result'] += ' (WITH WAIVER)'
                                subtest['waiver_reason'] = reason

def apply_testsuite_level_waivers(test_suite_entry, testsuite_waivers):
    """Apply testsuite-level waivers to matching failed testcases or subtests."""
    # Get the test_suite_name considering different keys
    test_suite_name = test_suite_entry.get('Test_suite') or test_suite_entry.get('Test_suite_name')
    # Apply waivers to all applicable failed tests within specific TestSuites
    for waiver in testsuite_waivers:
        target_testsuite = waiver['TestSuite']
        reason = waiver['Reason']
        if test_suite_name == target_testsuite:
            # For BSA/SBSA: apply to testcases
            for testcase in test_suite_entry.get('testcases', []):
                if _mark_failed_case_waived(testcase, reason):
                    _mark_failed_subtests_waived(testcase.get('subtests', []), reason)
                    if verbose:
                        print(f"TestSuite-level waiver applied to testcase '{testcase.get('Test_case')}' in TestSuite '{target_testsuite}' with reason: {reason}")

            # For other structures: apply to subtests
            for subtest in test_suite_entry.get('subtests', []):
                sub_test_result = subtest.get('sub_test_result')

                # Apply waiver only if the test has failed
                if isinstance(sub_test_result, dict):
                    if sub_test_result.get('FAILED', 0) > 0:
                        sub_test_result['FAILED'] -= 1
                        sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                        # Insert waiver_reason inside sub_test_result
                        sub_test_result['waiver_reason'] = reason
                        existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                        updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                        sub_test_result['fail_reasons'] = updated_fail_reasons
                        if verbose:
                            print(f"TestSuite-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' in TestSuite '{target_testsuite}' with reason: {reason}")
                elif isinstance(sub_test_result, str):
                    if 'FAILED' in sub_test_result.upper() or 'FAILURE' in sub_test_result.upper():
                        if '(WITH WAIVER)' not in sub_test_result.upper():
                            subtest['sub_test_result'] += ' (WITH WAIVER)'
                            subtest['waiver_reason'] = reason
                            if verbose:
                                print(f"TestSuite-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' in TestSuite '{target_testsuite}' with reason: {reason}")

    # SBMR: also apply within nested Test_cases for matching Test_suite
    if test_suite_entry.get('Test_cases') and testsuite_waivers:
        for waiver in testsuite_waivers:
            target_testsuite = waiver['TestSuite']
            reason = waiver['Reason']
            if test_suite_name == target_testsuite:
                for case in test_suite_entry.get('Test_cases', []) or []:
                    for subtest in case.get('subtests', []) or []:
                        sub_test_result = subtest.get('sub_test_result')
                        if isinstance(sub_test_result, dict):
                            if sub_test_result.get('FAILED', 0) > 0:
                                sub_test_result['FAILED'] -= 1
                                sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                                sub_test_result['waiver_reason'] = reason
                                existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                                updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                                sub_test_result['fail_reasons'] = updated_fail_reasons
                        elif isinstance(sub_test_result, str):
                            result_upper = sub_test_result.upper()
                            if 'FAILED' in result_upper or 'FAILURE' in result_upper:
                                if '(WITH WAIVER)' not in result_upper:
                                    subtest['sub_test_result'] += ' (WITH WAIVER)'
                                    subtest['waiver_reason'] = reason

def apply_subsuite_level_waivers(test_suite_entry, subsuite_waivers):
    """Apply subsuite-level waivers where the parsed JSON has subsuite results."""
    # Apply waivers to all applicable failed subtests within specific SubSuites
    for waiver in subsuite_waivers:
        target_subsuite = waiver['SubSuite']
        reason = waiver['Reason']
        if test_suite_entry.get('Sub_test_suite') == target_subsuite:
            for subtest in test_suite_entry.get('subtests', []):
                sub_test_result = subtest.get('sub_test_result')

                # Apply waiver only if the test has failed
                if isinstance(sub_test_result, dict):
                    if sub_test_result.get('FAILED', 0) > 0:
                        sub_test_result['FAILED'] -= 1
                        sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                        # Insert waiver_reason inside sub_test_result
                        sub_test_result['waiver_reason'] = reason
                        existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                        updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                        sub_test_result['fail_reasons'] = updated_fail_reasons
                        if verbose:
                            print(f"SubSuite-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with reason: {reason}")
                elif isinstance(sub_test_result, str):
                    if 'FAILED' in sub_test_result.upper() or 'FAILURE' in sub_test_result.upper():
                        if '(WITH WAIVER)' not in sub_test_result.upper():
                            subtest['sub_test_result'] += ' (WITH WAIVER)'
                            subtest['waiver_reason'] = reason
                            if verbose:
                                print(f"SubSuite-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with reason: {reason}")

def apply_testcase_level_waivers(test_suite_entry, testcase_waivers):
    """Apply testcase-level waivers to matching failed testcases."""
    # Apply waivers to all applicable failed subtests within specific Test_cases
    for waiver in testcase_waivers:
        target_testcase = waiver['Test_case']
        reason = waiver['Reason']

        # For BSA/SBSA: apply directly to testcases
        for testcase in test_suite_entry.get('testcases', []):
            test_case_name = testcase.get('Test_case', '')
            # Extract just the rule ID from "B_XXX_01 : 1" format
            test_case_id = test_case_name.split(':')[0].strip() if ':' in test_case_name else test_case_name

            if test_case_id == target_testcase or test_case_name == target_testcase:
                if _mark_failed_case_waived(testcase, reason):
                    _mark_failed_subtests_waived(testcase.get('subtests', []), reason)
                    if verbose:
                        print(f"Test_case-level waiver applied to testcase '{test_case_name}' with reason: {reason}")

        # For other structures: apply to subtests
        if test_suite_entry.get('Test_case') == target_testcase:
            for subtest in test_suite_entry.get('subtests', []):
                sub_test_result = subtest.get('sub_test_result')

                # Apply waiver only if the test has failed
                if isinstance(sub_test_result, dict):
                    if sub_test_result.get('FAILED', 0) > 0:
                        sub_test_result['FAILED'] -= 1
                        sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                        # Insert waiver_reason inside sub_test_result
                        sub_test_result['waiver_reason'] = reason
                        existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                        updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                        sub_test_result['fail_reasons'] = updated_fail_reasons
                        if verbose:
                            print(f"Test_case-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with reason: {reason}")
                elif isinstance(sub_test_result, str):
                    if 'FAILED' in sub_test_result.upper() or 'FAILURE' in sub_test_result.upper():
                        if '(WITH WAIVER)' not in sub_test_result.upper():
                            subtest['sub_test_result'] += ' (WITH WAIVER)'
                            subtest['waiver_reason'] = reason
                            if verbose:
                                print(f"Test_case-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with reason: {reason}")

    # SBMR: when Test_case matches at nested level
    if test_suite_entry.get('Test_cases') and testcase_waivers:
        for waiver in testcase_waivers:
            target_testcase = waiver['Test_case']
            reason = waiver['Reason']
            for case in test_suite_entry.get('Test_cases', []) or []:
                if case.get('Test_case') == target_testcase:
                    for subtest in case.get('subtests', []) or []:
                        sub_test_result = subtest.get('sub_test_result')
                        if isinstance(sub_test_result, dict):
                            if sub_test_result.get('FAILED', 0) > 0:
                                sub_test_result['FAILED'] -= 1
                                sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                                sub_test_result['waiver_reason'] = reason
                                existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                                updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                                sub_test_result['fail_reasons'] = updated_fail_reasons
                        elif isinstance(sub_test_result, str):
                            result_upper = sub_test_result.upper()
                            if 'FAILED' in result_upper or 'FAILURE' in result_upper:
                                if '(WITH WAIVER)' not in result_upper:
                                    subtest['sub_test_result'] += ' (WITH WAIVER)'
                                    subtest['waiver_reason'] = reason

def apply_subtest_level_waivers(test_suite_entry, subtest_waivers, suite_name):
    """Apply subtest-level waivers, including nested BSA/SBSA subtests."""
    # For BSA/SBSA: apply waivers to subtests within testcases
    if suite_name.upper() in ['BSA', 'SBSA', 'VBSA']:
        for testcase in test_suite_entry.get('testcases', []):
            testcase_name = testcase.get('Test_case', '')
            testcase_id = testcase_name.split(':')[0].strip() if ':' in testcase_name else testcase_name

            # Check every nested subtest, not only direct children of the
            # testcase, so deeper SBSA/BSA rule failures can be waived.
            for subtest in _iter_nested_subtests(testcase.get('subtests', [])):
                sub_rule_id = _subtest_rule_id(subtest)
                sub_test_number = subtest.get('sub_Test_Number', '')
                sub_test_path = subtest.get('sub_Test_Path', '')
                sub_test_desc = subtest.get('sub_Test_Description', '')
                sub_test_result = subtest.get('sub_test_result', '')

                # Check if this subtest has a waiver
                for waiver in subtest_waivers:
                    # Waiver must match the testcase
                    waiver_testcase = waiver.get('Test_case', '')
                    waiver_testcase_id = waiver_testcase.split(':')[0].strip() if ':' in waiver_testcase else waiver_testcase

                    if waiver_testcase_id != testcase_id and waiver_testcase != testcase_id:
                        continue

                    # sub_Test_Path is safest for nested logs because the same
                    # sub_Test_Number can appear in different parent branches.
                    # Number, rule id, and description are kept as fallbacks for
                    # old waiver files and hand-written waivers.
                    waiver_id = waiver.get('sub_Rule_ID', '')
                    waiver_number = waiver.get('sub_Test_Number', '')
                    waiver_path = waiver.get('sub_Test_Path', '')
                    waiver_desc = waiver.get('sub_Test_Description', '')
                    reason = waiver.get('Reason', '')

                    match = False
                    if waiver_path and waiver_path == sub_test_path:
                        match = True
                    elif waiver_number and waiver_number == sub_test_number:
                        match = True
                    elif waiver_id and waiver_id == sub_rule_id:
                        match = True
                    elif waiver_desc and waiver_desc == sub_test_desc:
                        match = True

                    if match and isinstance(sub_test_result, str):
                        if 'FAILED' in sub_test_result.upper() and '(WITH WAIVER)' not in sub_test_result.upper():
                            subtest['sub_test_result'] = sub_test_result + ' (WITH WAIVER)'
                            subtest['waiver_reason'] = reason
                            if verbose:
                                print(f"Subtest-level waiver applied to subtest '{sub_rule_id}' ({sub_test_desc}) in testcase '{testcase_name}' with reason: {reason}")
                            break  # Waiver applied

    # Apply waivers to individual subtests based on SubTestID or sub_Test_Description
    for subtest in test_suite_entry.get('subtests', []):
        sub_test_result = subtest.get('sub_test_result')

        if isinstance(sub_test_result, dict):
            # For FWTSResults.json and STANDALONE JSONs where sub_test_result is a dict with result counts
            subtest_description = subtest.get('sub_Test_Description')
            subtest_number = subtest.get('sub_Test_Number')

            for waiver in subtest_waivers:
                waiver_desc = waiver.get('sub_Test_Description')
                # For FWTS and STANDALONE, use descriptions
                if waiver_desc:
                    cleaned_waiver_desc = clean_description(waiver_desc)
                    cleaned_subtest_desc = clean_description(subtest_description)
                    # Special handling for "Boot sources" TestSuite
                    if suite_name.upper() == 'STANDALONE':
                        # If TestSuite-level waiver is applied, all subtests should have waivers already
                        # Otherwise, handle individual subtest waivers
                        if cleaned_waiver_desc in cleaned_subtest_desc:
                            # Apply waiver
                            failed = sub_test_result.get('FAILED', 0)
                            failed_with_waiver = sub_test_result.get('FAILED_WITH_WAIVER', 0)

                            if failed <= 0:
                                continue

                            sub_test_result['FAILED'] = failed - 1
                            sub_test_result['FAILED_WITH_WAIVER'] = failed_with_waiver + 1

                            # Add waiver_reason inside sub_test_result
                            reason = waiver.get('Reason', '')
                            if reason:
                                sub_test_result['waiver_reason'] = reason
                                existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                                updated_fail_reasons = [(s + ' (WITH WAIVER)') for fr in existing_fail_reasons for s in (fr if isinstance(fr, list) else [fr])]
                                sub_test_result['fail_reasons'] = updated_fail_reasons
                            if verbose:
                                print(f"Subtest-level waiver applied to subtest '{subtest_description}' with reason: {reason}")
                            break  # Waiver applied, exit the loop
                    else:
                        # For FWTS, BBSR-FWTS, and other suites
                        if cleaned_waiver_desc == cleaned_subtest_desc:
                            # Apply waiver
                            if isinstance(sub_test_result, dict):
                                failed = sub_test_result.get('FAILED', 0)
                                failed_with_waiver = sub_test_result.get('FAILED_WITH_WAIVER', 0)
                                if failed > 0:
                                    sub_test_result['FAILED'] = failed - 1
                                    sub_test_result['FAILED_WITH_WAIVER'] = failed_with_waiver + 1
                                else:
                                    sub_test_result['FAILED_WITH_WAIVER'] = failed_with_waiver + 1
                            else:
                                if 'FAILED (WITH WAIVER)' not in sub_test_result.upper() and 'FAILURE (WITH WAIVER)' not in sub_test_result.upper():
                                    subtest['sub_test_result'] += ' (WITH WAIVER)'
                            # Add waiver_reason inside sub_test_result
                            reason = waiver.get('Reason', '')
                            if reason:
                                sub_test_result['waiver_reason'] = reason
                                existing_fail_reasons = _as_list(sub_test_result.get('fail_reasons'))
                                updated_fail_reasons = [fr + ' (WITH WAIVER)' for fr in existing_fail_reasons]
                                sub_test_result['fail_reasons'] = updated_fail_reasons
                            if verbose:
                                print(f"Subtest-level waiver applied to subtest '{subtest_description}' with reason: {reason}")
                            break  # Waiver applied, exit the loop

        elif isinstance(sub_test_result, str):
            # Only apply waivers to FAILED/FAILURE tests
            if 'FAILED' not in sub_test_result.upper() and 'FAILURE' not in sub_test_result.upper():
                continue

            subtest_description = subtest.get('sub_Test_Description')
            subtest_number = subtest.get('sub_Test_Number')

            # Get the subtest_id based on the suite
            if suite_name.upper() in ['SCT', 'BBSR-SCT']:
                subtest_id = subtest.get('sub_Test_GUID')
            else:
                subtest_id = subtest_number

            for waiver in subtest_waivers:
                waiver_desc = waiver.get('sub_Test_Description')
                waiver_id = waiver.get('SubTestID')
                if suite_name.upper() in ['FWTS', 'STANDALONE', 'BBSR-FWTS','PFDI']:
                    # For FWTS, STANDALONE, and BBSR-FWTS, use descriptions
                    if waiver_desc:
                        cleaned_waiver_desc = clean_description(waiver_desc)
                        cleaned_subtest_desc = clean_description(subtest_description)
                        if cleaned_waiver_desc in cleaned_subtest_desc:
                            # Apply waiver
                            if 'FAILED (WITH WAIVER)' not in sub_test_result.upper() and 'FAILURE (WITH WAIVER)' not in sub_test_result.upper():
                                subtest['sub_test_result'] += ' (WITH WAIVER)'
                            # Add waiver_reason inside sub_test_result
                            reason = waiver.get('Reason', '')
                            if reason:
                                subtest['sub_test_result'] += f', waiver_reason: "{reason}"'  # Adding inside sub_test_result
                            if verbose:
                                print(f"Subtest-level waiver applied to subtest '{subtest_description}' with reason: {reason}")
                            break
                elif suite_name.upper() == 'SBMR':
                    # For SBMR, allow description-based matching as well
                    if waiver_desc:
                        cleaned_waiver_desc = clean_description(waiver_desc)
                        cleaned_subtest_desc = clean_description(subtest_description)
                        if cleaned_waiver_desc in cleaned_subtest_desc:
                            if 'FAILED (WITH WAIVER)' not in sub_test_result.upper() and 'FAILURE (WITH WAIVER)' not in sub_test_result.upper():
                                subtest['sub_test_result'] += ' (WITH WAIVER)'
                            reason = waiver.get('Reason', '')
                            if reason:
                                subtest['waiver_reason'] = reason
                            if verbose:
                                print(f"Subtest-level waiver applied to subtest '{subtest_description}' with reason: {reason}")
                            break
                else:
                    # For other suites, check SubTestID and description
                    if waiver_id and waiver_id == subtest_id:
                        # Apply waiver
                        if 'FAILED (WITH WAIVER)' not in sub_test_result.upper() and 'FAILURE (WITH WAIVER)' not in sub_test_result.upper():
                            subtest['sub_test_result'] += ' (WITH WAIVER)'
                        # Add waiver_reason as a separate key
                        reason = waiver.get('Reason', '')
                        if reason:
                            subtest['waiver_reason'] = reason
                        if verbose:
                            print(f"Subtest-level waiver applied to subtest '{subtest.get('sub_Test_Description')}' with SubTestID '{subtest_id}' and reason: {reason}")
                        break
                    elif waiver_desc:
                        cleaned_waiver_desc = clean_description(waiver_desc)
                        cleaned_subtest_desc = clean_description(subtest_description)
                        if cleaned_waiver_desc == cleaned_subtest_desc:
                            # Apply waiver
                            if 'FAILED (WITH WAIVER)' not in sub_test_result.upper() and 'FAILURE (WITH WAIVER)' not in sub_test_result.upper():
                                subtest['sub_test_result'] += ' (WITH WAIVER)'
                            # Add waiver_reason as a separate key
                            reason = waiver.get('Reason', '')
                            if reason:
                                subtest['waiver_reason'] = reason
                            if verbose:
                                print(f"Subtest-level waiver applied to subtest '{subtest_description}' with reason: {reason}")
                            break
            # Handle other cases if needed

    # SBMR: also walk nested Test_cases -> subtests for subtest-level waivers
    if suite_name.upper() == 'SBMR' and test_suite_entry.get('Test_cases') and subtest_waivers:
        for case in test_suite_entry.get('Test_cases', []) or []:
            for subtest in case.get('subtests', []) or []:
                sub_test_result = subtest.get('sub_test_result')
                # Apply only to failures
                if isinstance(sub_test_result, str) and ('FAILED' not in sub_test_result.upper() and 'FAILURE' not in sub_test_result.upper()):
                    continue
                subtest_description = subtest.get('sub_Test_Description')
                subtest_number = subtest.get('sub_Test_Number')
                for waiver in subtest_waivers:
                    waiver_desc = waiver.get('sub_Test_Description')
                    waiver_id = waiver.get('SubTestID')
                    if waiver_desc:
                        if clean_description(waiver_desc) in clean_description(subtest_description or ''):
                            if isinstance(sub_test_result, dict):
                                failed = sub_test_result.get('FAILED', 0)
                                if failed > 0:
                                    sub_test_result['FAILED'] = failed - 1
                                    sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                                sub_test_result['waiver_reason'] = waiver.get('Reason', '')
                            elif isinstance(sub_test_result, str):
                                if ' (WITH WAIVER)' not in sub_test_result.upper():
                                    subtest['sub_test_result'] += ' (WITH WAIVER)'
                                reason = waiver.get('Reason', '')
                                if reason:
                                    subtest['waiver_reason'] = reason
                            break
                    elif waiver_id and waiver_id == subtest_number:
                        if isinstance(sub_test_result, dict):
                            failed = sub_test_result.get('FAILED', 0)
                            if failed > 0:
                                sub_test_result['FAILED'] = failed - 1
                                sub_test_result['FAILED_WITH_WAIVER'] = sub_test_result.get('FAILED_WITH_WAIVER', 0) + 1
                            sub_test_result['waiver_reason'] = waiver.get('Reason', '')
                        elif isinstance(sub_test_result, str):
                            if ' (WITH WAIVER)' not in sub_test_result.upper():
                                subtest['sub_test_result'] += ' (WITH WAIVER)'
                            reason = waiver.get('Reason', '')
                            if reason:
                                subtest['waiver_reason'] = reason
                        break

def apply_waivers(suite_name, json_file, waiver_file='waiver.json', output_json_file=None):
    """Apply all matching waivers to one parsed JSON file."""
    # Load the JSON data
    try:
        with open(json_file, 'r', encoding='utf-8') as json_handle:
            json_data = json.load(json_handle)
    except Exception as err:
        if verbose:
            print(f"WARNING: Failed to read or parse {json_file}: {err}")
        return

    # Load waiver.json
    try:
        with open(waiver_file, 'r', encoding='utf-8') as waiver_handle:
            waiver_data = json.load(waiver_handle)
    except Exception as err:
        if verbose:
            print(f"INFO: Failed to read or parse {waiver_file}: {err}")
        return

    # Load test_category.json if provided
    if output_json_file:
        try:
            with open(output_json_file, 'r', encoding='utf-8') as output_handle:
                output_json_data = json.load(output_handle)
        except Exception as err:
            if verbose:
                print(f"WARNING: Failed to read or parse {output_json_file}: {err}")
            output_json_data = None
    else:
        output_json_data = None

    # Get waivers for the suite, categorized by their scope
    suite_level_waivers, testsuite_level_waivers, subsuite_level_waivers, testcase_level_waivers, subtest_level_waivers = load_waivers(waiver_data, suite_name)

    if not (suite_level_waivers or testsuite_level_waivers or (suite_name.upper() in ['SCT', 'STANDALONE', 'BBSR-SCT', 'BBSR-FWTS', "SBMR", 'BSA', 'SBSA', 'VBSA', 'SCMI'] and (subsuite_level_waivers or testcase_level_waivers)) or subtest_level_waivers):
        if verbose:
            print(f"No valid waivers found for suite '{suite_name}'. No changes applied.")
        return

    # Handle different json_data structures
    if 'test_results' in json_data:
        # For fwts.json, sct.json, and STANDALONE JSONs
        test_suite_entries = json_data['test_results']
    elif isinstance(json_data, list):
        # For BSA/SBSA json
        test_suite_entries = json_data
    elif isinstance(json_data, dict):
        test_suite_entries = [json_data]
    else:
        if verbose:
            print(f"ERROR: Unexpected JSON data structure in {json_file}")
        return

    # Process each test suite in the JSON data
    for test_suite_entry in test_suite_entries:
        test_suite_name = test_suite_entry.get('Test_suite') or test_suite_entry.get('Test_suite_name')
        if not test_suite_name:
            continue  # Skip entries that are not test suites

        # Determine if waivers should be applied based on test_category.json
        if output_json_data is None:
            # test_category.json not provided, apply all waivers
            waivable = True
        else:
            # Check if the test suite is waivable according to test_category.json
            waivable = False
            for _category_id, category_rows in output_json_data.items():
                # category_rows is a list from test_category.json.
                for row in category_rows:
                    if row.get("Suite", "").lower() == suite_name.lower() and row.get("Test Suite", "").lower() == test_suite_name.lower():
                        if row.get("Waivable", "").lower() == "yes":
                            waivable = True
                            break  # Found a waivable test suite, exit the loops
                if waivable:
                    break

        if not waivable:
            # Do not process non-waivable test suites
            continue

        # Apply suite-level waivers if any
        if suite_level_waivers:
            apply_suite_level_waivers(test_suite_entry, suite_level_waivers)

        # Apply TestSuite-level waivers if any
        if testsuite_level_waivers:
            apply_testsuite_level_waivers(test_suite_entry, testsuite_level_waivers)

        # Apply Test_case level waivers for BSA/SBSA and other suites
        if testcase_level_waivers:
            if suite_name.upper() in ['BSA', 'SBSA', 'VBSA', 'SCT', 'STANDALONE', 'BBSR-SCT', 'BBSR-FWTS', 'BBSR-TPM', 'SCMI']:
                apply_testcase_level_waivers(test_suite_entry, testcase_level_waivers)

        # Include 'BBSR-SCT' and 'BBSR-FWTS' suites
        # Only apply SubSuite and Test_case level waivers if the suite is 'SCT', 'STANDALONE', 'BBSR-SCT', or 'BBSR-FWTS'
        if suite_name.upper() in ['SCT', 'STANDALONE', 'BBSR-SCT', 'BBSR-FWTS', 'BBSR-TPM']:
            # Apply SubSuite-level waivers if any
            if subsuite_level_waivers:
                apply_subsuite_level_waivers(test_suite_entry, subsuite_level_waivers)

            # Apply Test_case-level waivers if any
            if testcase_level_waivers:
                apply_testcase_level_waivers(test_suite_entry, testcase_level_waivers)

        # SBMR: apply SubSuite/Test_case level waivers without modifying the original condition
        if suite_name.upper() == 'SBMR':
            if subsuite_level_waivers:
                apply_subsuite_level_waivers(test_suite_entry, subsuite_level_waivers)
            if testcase_level_waivers:
                apply_testcase_level_waivers(test_suite_entry, testcase_level_waivers)

        # Apply subtest-level waivers
        if subtest_level_waivers:
            apply_subtest_level_waivers(test_suite_entry, subtest_level_waivers, suite_name)

        # Subtest waivers are applied at the leaf/branch where they match. This
        # pass then updates failed parents only when no failed child remains
        # unwaived, keeping mixed waived/unwaived failures visible.
        if suite_name.upper() in ('BSA', 'SBSA', 'VBSA'):
            for testcase in test_suite_entry.get('testcases', []):
                _propagate_nested_bsa_waivers(testcase)
        elif suite_name.upper() == 'STANDALONE':
            _propagate_standalone_waiver(test_suite_entry)

        # Update test suite summary
        # Determine the summary field based on suite name
        if suite_name.upper() in ['SCT', 'BBSR-SCT', 'BBSR-TPM']:
            summary_field = 'test_case_summary'
        elif suite_name.upper() == 'STANDALONE':
            summary_field = 'test_suite_summary'
        else:
            summary_field = 'test_suite_summary'

        if suite_name.upper() in ('BSA', 'SBSA', 'VBSA'):
            passed = 0
            partial = 0
            warnings = 0
            skipped = 0
            failed = 0
            pal = 0
            notimpl = 0
            waived = 0

            # Count total rules: only count main testcases, not subtests
            testcases = test_suite_entry.get('testcases', [])
            total_rules = len(testcases)

            # Process results from testcases only
            for testcase in testcases:
                test_result = testcase.get('Test_result', testcase.get('test_result', ''))
                if isinstance(test_result, str):
                    result_upper = test_result.upper()
                    if 'FAILED' in result_upper:
                        if 'WITH WAIVER' in result_upper:
                            waived += 1
                        else:
                            failed += 1
                    elif 'PAL NOT SUPPORTED' in result_upper:
                        pal += 1
                    elif 'TEST NOT IMPLEMENTED' in result_upper:
                        notimpl += 1
                    elif 'SKIPPED' in result_upper:
                        skipped += 1
                    elif 'STATUS' in result_upper:
                        warnings += 1
                    elif 'PARTIAL' in result_upper:
                        partial += 1
                    elif 'PASS' in result_upper:
                        passed += 1

            test_suite_entry['test_suite_summary'] = {
                "Total Rules Run": total_rules,
                "Passed": passed,
                "Passed (Partial)": partial,
                "Warnings": warnings,
                "Skipped": skipped,
                "Failed": failed,
                "PAL Not Supported": pal,
                "Not Implemented": notimpl,
                "Total_failed_with_waiver": waived,
            }
        else:
            if suite_name.upper() == 'SCMI':
                total_passed = 0
                total_failed = 0
                total_failed_with_waiver = 0
                total_aborted = 0
                total_skipped = 0
                total_warnings = 0

                for testcase in test_suite_entry.get('testcases', []):
                    test_result = testcase.get('Test_result', '')
                    if isinstance(test_result, str):
                        result_upper = test_result.upper()
                        if 'FAILED' in result_upper:
                            if '(WITH WAIVER)' in result_upper:
                                total_failed_with_waiver += 1
                            else:
                                total_failed += 1
                        elif 'ABORTED' in result_upper:
                            total_aborted += 1
                        elif 'SKIPPED' in result_upper:
                            total_skipped += 1
                        elif 'WARNING' in result_upper:
                            total_warnings += 1
                        elif 'PASS' in result_upper:
                            total_passed += 1

                test_suite_entry['test_suite_summary'] = {
                    "total_passed": total_passed,
                    "total_failed": total_failed,
                    "total_failed_with_waiver": total_failed_with_waiver,
                    "total_aborted": total_aborted,
                    "total_skipped": total_skipped,
                    "total_warnings": total_warnings,
                }
            elif summary_field in test_suite_entry:
                # Reset counters
                total_passed = 0
                total_failed = 0
                total_failed_with_waiver = 0
                total_aborted = 0
                total_skipped = 0
                total_warnings = 0
                total_ignored = 0

                for subtest in test_suite_entry.get('subtests', []):
                    sub_test_result = subtest.get('sub_test_result')
                    if isinstance(sub_test_result, dict):
                        total_passed += sub_test_result.get('PASSED', 0)
                        total_failed += sub_test_result.get('FAILED', 0)
                        total_failed_with_waiver += sub_test_result.get('FAILED_WITH_WAIVER', 0)
                        total_aborted += sub_test_result.get('ABORTED', 0)
                        total_skipped += sub_test_result.get('SKIPPED', 0)
                        total_warnings += sub_test_result.get('WARNINGS', 0)
                    elif isinstance(sub_test_result, str):
                        result_upper = sub_test_result.upper()
                        if 'PASS' in result_upper:
                            total_passed += 1
                        elif 'FAIL' in result_upper:
                            if '(WITH WAIVER)' in result_upper:
                                total_failed_with_waiver += 1
                            else:
                                total_failed += 1
                        elif 'ABORTED' in result_upper:
                            total_aborted += 1
                        elif 'SKIPPED' in result_upper:
                            total_skipped += 1
                        elif 'WARNING' in result_upper:
                            total_warnings += 1
                        else:
                            # anything else (IGNORED, NOT SUPPORTED, etc.)
                            total_ignored += 1

                # Update the summary field with the new counts
                test_suite_entry[summary_field] = {
                    'total_passed': total_passed,
                    'total_failed': total_failed,
                    'total_failed_with_waiver': total_failed_with_waiver,
                    'total_aborted': total_aborted,
                    'total_skipped': total_skipped,
                    'total_warnings': total_warnings,
                    'total_ignored': total_ignored,
                }

        # SBMR: recompute per-case and roll up to suite summary (without changing original logic)
        if suite_name.upper() == 'SBMR' and test_suite_entry.get('Test_cases'):
            tp = tf = tfw = ta = ts = tw = ti = 0
            for case in test_suite_entry.get('Test_cases', []) or []:
                ctp = ctf = ctfw = cta = cts = ctw = cti = 0
                for st in case.get('subtests', []) or []:
                    r = st.get('sub_test_result')
                    if isinstance(r, dict):
                        ctp += r.get('PASSED', 0)
                        ctf += r.get('FAILED', 0)
                        ctfw += r.get('FAILED_WITH_WAIVER', 0)
                        cta += r.get('ABORTED', 0)
                        cts += r.get('SKIPPED', 0)
                        ctw += r.get('WARNINGS', 0)
                    elif isinstance(r, str):
                        ru = r.upper()
                        if 'PASS' in ru:
                            ctp += 1
                        elif 'FAIL' in ru:
                            if '(WITH WAIVER)' in ru:
                                ctfw += 1
                            else:
                                ctf += 1
                        elif 'ABORTED' in ru:
                            cta += 1
                        elif 'SKIPPED' in ru:
                            cts += 1
                        elif 'WARNING' in ru:
                            ctw += 1
                        else:
                            cti += 1
                if 'test_case_summary' in case:
                    case['test_case_summary'] = {
                        'total_passed': ctp,
                        'total_failed': ctf,
                        'total_failed_with_waiver': ctfw,
                        'total_aborted': cta,
                        'total_skipped': cts,
                        'total_warnings': ctw,
                        'total_ignored': cti,
                    }
                tp += ctp; tf += ctf; tfw += ctfw; ta += cta; ts += cts; tw += ctw; ti += cti
            test_suite_entry[summary_field] = {
                'total_passed': tp,
                'total_failed': tf,
                'total_failed_with_waiver': tfw,
                'total_aborted': ta,
                'total_skipped': ts,
                'total_warnings': tw,
                'total_ignored': ti,
            }

    # Recalculate test_suite_summary for BSA/SBSA from per-testcase results (including waivers)
    # Count only testcases (not subtests) to match original logs and be consistent with "Total Rules Run"
    if suite_name.upper() in ('BSA', 'SBSA', 'VBSA') and "test_results" in json_data:
        for test_suite in json_data.get("test_results", []):
            suite_totals = {
                "Total Rules Run": 0,
                "Passed": 0,
                "Passed (Partial)": 0,
                "Warnings": 0,
                "Skipped": 0,
                "Failed": 0,
                "PAL Not Supported": 0,
                "Not Implemented": 0,
                "Total_failed_with_waiver": 0,
            }

            for testcase in test_suite.get("testcases", []):
                # Count the testcase itself ONLY (not subtests)
                test_result = testcase.get("Test_result", "").upper()
                if "WITH WAIVER" in test_result:
                    suite_totals["Total_failed_with_waiver"] += 1
                elif "FAILED" in test_result:
                    suite_totals["Failed"] += 1
                elif "PASSED(*PARTIAL)" in test_result or "PASSED (PARTIAL)" in test_result:
                    suite_totals["Passed (Partial)"] += 1
                elif "TEST NOT IMPLEMENTED" in test_result:
                    suite_totals["Not Implemented"] += 1
                elif "PAL NOT SUPPORTED" in test_result:
                    suite_totals["PAL Not Supported"] += 1
                elif "SKIPPED" in test_result:
                    suite_totals["Skipped"] += 1
                elif "WARNING" in test_result:
                    suite_totals["Warnings"] += 1
                elif "PASSED" in test_result:
                    suite_totals["Passed"] += 1

                suite_totals["Total Rules Run"] += 1

            test_suite["test_suite_summary"] = suite_totals

    # Recalculate SCMI suite_summary from testcases so waiver counts are reflected
    if suite_name.upper() == 'SCMI' and "test_results" in json_data:
        scm_totals = {
            "total_passed": 0,
            "total_failed": 0,
            "total_failed_with_waiver": 0,
            "total_aborted": 0,
            "total_skipped": 0,
            "total_warnings": 0,
        }
        for suite_obj in json_data.get("test_results", []):
            for testcase in suite_obj.get("testcases", []):
                test_result = (testcase.get("Test_result") or "").upper()
                if "FAILED" in test_result and "WITH WAIVER" in test_result:
                    scm_totals["total_failed_with_waiver"] += 1
                elif "FAILED" in test_result:
                    scm_totals["total_failed"] += 1
                elif "ABORTED" in test_result:
                    scm_totals["total_aborted"] += 1
                elif "SKIPPED" in test_result:
                    scm_totals["total_skipped"] += 1
                elif "WARNING" in test_result:
                    scm_totals["total_warnings"] += 1
                elif "PASSED" in test_result:
                    scm_totals["total_passed"] += 1
        json_data["suite_summary"] = scm_totals

    if "suite_summary" in json_data and isinstance(json_data["suite_summary"], dict) and suite_name.upper() != 'SCMI':
        if suite_name.upper() in ('BSA', 'SBSA', 'VBSA'):
            totals = {
                "Total Rules Run": 0,
                "Passed": 0,
                "Passed (Partial)": 0,
                "Warnings": 0,
                "Skipped": 0,
                "Failed": 0,
                "PAL Not Supported": 0,
                "Not Implemented": 0,
                "Total_failed_with_waiver": 0,
            }
            if "test_results" in json_data and isinstance(json_data["test_results"], list):
                for suite_obj in json_data["test_results"]:
                    s = suite_obj.get("test_suite_summary", {})
                    totals["Total Rules Run"] += s.get("Total Rules Run", 0)
                    totals["Passed"] += s.get("Passed", 0)
                    totals["Passed (Partial)"] += s.get("Passed (Partial)", 0)
                    totals["Warnings"] += s.get("Warnings", 0)
                    totals["Skipped"] += s.get("Skipped", 0)
                    totals["Failed"] += s.get("Failed", 0)
                    totals["PAL Not Supported"] += s.get("PAL Not Supported", 0)
                    totals["Not Implemented"] += s.get("Not Implemented", 0)
                    totals["Total_failed_with_waiver"] += s.get("Total_failed_with_waiver", 0)
            json_data["suite_summary"] = totals
        else:
            total_passed_top = 0
            total_failed_top = 0
            total_failed_with_waiver_top = 0
            total_aborted_top = 0
            total_skipped_top = 0
            total_warnings_top = 0
            total_ignored_top = 0  # adjust if you track ignored at sub-level

            if "test_results" in json_data and isinstance(json_data["test_results"], list):
                for suite_obj in json_data["test_results"]:
                    # Prefer the more detailed test_case_summary when it exists
                    if (
                        "test_case_summary" in suite_obj
                        and isinstance(suite_obj["test_case_summary"], dict)
                    ):
                        summary = suite_obj["test_case_summary"]
                    else:
                        summary = suite_obj.get("test_suite_summary", {})

                    total_passed_top              += summary.get("total_passed", 0)
                    total_failed_top              += summary.get("total_failed", 0)
                    total_failed_with_waiver_top  += summary.get("total_failed_with_waiver", 0)
                    total_aborted_top             += summary.get("total_aborted", 0)
                    total_skipped_top             += summary.get("total_skipped", 0)
                    total_warnings_top            += summary.get("total_warnings", 0)
                    total_ignored_top             += summary.get("total_ignored", 0)

            # normalize suite_summary to lowercase keys
            json_data["suite_summary"] = {
                "total_passed":               total_passed_top,
                "total_failed":               total_failed_top,
                "total_failed_with_waiver":   total_failed_with_waiver_top,
                "total_aborted":              total_aborted_top,
                "total_skipped":              total_skipped_top,
                "total_warnings":             total_warnings_top,
                "total_ignored":              total_ignored_top,
            }

    # Recalculate global total_summary for BSA/SBSA from all suites
    if suite_name.upper() in ('BSA', 'SBSA', 'VBSA') and "test_results" in json_data:
        global_passed = 0
        global_failed = 0
        global_failed_with_waiver = 0
        global_skipped = 0
        global_partial = 0
        global_pal = 0
        global_notimpl = 0
        global_total = 0
        global_warnings = 0

        for suite_obj in json_data.get("test_results", []):
            suite_summary = suite_obj.get("test_suite_summary", {})
            global_total += suite_summary.get("Total Rules Run", 0)
            global_passed += suite_summary.get("Passed", 0)
            global_failed += suite_summary.get("Failed", 0)
            global_failed_with_waiver += suite_summary.get("Total_failed_with_waiver", 0)
            global_skipped += suite_summary.get("Skipped", 0)
            global_partial += suite_summary.get("Passed (Partial)", 0)
            global_pal += suite_summary.get("PAL Not Supported", 0)
            global_notimpl += suite_summary.get("Not Implemented", 0)
            global_warnings += suite_summary.get("Warnings", 0)

    # Write the updated JSON data back to the file
    try:
        with open(json_file, 'w', encoding='utf-8') as json_handle:
            json.dump(json_data, json_handle, indent=4)
        print(f"Waivers successfully applied and '{json_file}' has been updated.")
    except Exception as err:
        if verbose:
            print(f"ERROR: Failed to write updated data to {json_file}: {err}")
        return

def main():
    """Parse command line arguments and apply waivers."""
    parser = argparse.ArgumentParser(description='Apply waivers to test suite JSON results.')
    parser.add_argument('suite_name', help='Name of the test suite')
    parser.add_argument('json_file', help='Path to the JSON file')
    parser.add_argument('waiver_file', nargs='?', default='waiver.json', help='Path to the waiver file (default: waiver.json)')
    parser.add_argument('output_json_file', nargs='?', default=None, help='Path to the test category file (default: None)')
    parser.add_argument('--quiet', action='store_true', help='Suppress detailed output')
    args = parser.parse_args()

    # Set the global verbosity flag
    global verbose
    verbose = not args.quiet

    # Now call the apply_waivers function
    apply_waivers(args.suite_name, args.json_file, args.waiver_file, args.output_json_file)

if __name__ == '__main__':
    main()
