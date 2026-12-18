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

"""Check SR suite selection and compatibility with legacy configs."""

import configparser
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

COMMON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(COMMON / "log_parser"))
from run_profile import resolve_run_profile


class RunProfileTests(unittest.TestCase):
    """Check the config reader used by both execution and reporting."""

    def test_runner_and_report_agree(self):
        """Both public commands must agree on all eight run-mode combinations."""
        presets = {
            (False, False): "default BSA SCT SCRT FWTS",
            (True, False): ("server BSA SBSA SCT SCRT FWTS SBMR-IB SBMR-OOB "
                            "BBSR-SCT BBSR-FWTS BBSR-TPM"),
            (False, True): "virtual VBSA SCT SCRT FWTS",
        }
        with tempfile.TemporaryDirectory() as config_dir:
            path = Path(config_dir) / "acs_run_config.ini"
            for custom, server, virtual in product((False, True), repeat=3):
                path.write_text(f"[AUTOMATION]\ncustom_run={custom}\n"
                                f"server_run={server}\nvirtual_run={virtual}\n"
                                "[SBMR]\nautomation_sbmr_out_of_band_run=true\n")
                expected = presets.get((server, virtual))
                if custom:
                    expected = "custom SBMR-OOB"
                commands = ([COMMON / "parser/Parser.py", "--run-plan", "--config", path],
                            [COMMON / "log_parser/run_profile.py", path])
                for cmd in commands:
                    with self.subTest(custom=custom, server=server, virtual=virtual,
                                      command=cmd[0]):
                        result = subprocess.run([sys.executable, *cmd], text=True,
                                                capture_output=True, check=False)
                        if expected is None:
                            self.assertNotEqual(result.returncode, 0)
                            self.assertIn("server_run and virtual_run", result.stderr)
                        else:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            self.assertEqual(result.stdout.strip(), expected)

    def test_only_active_flags_are_validated(self):
        config = configparser.ConfigParser()
        config.read_dict({"AUTOMATION": {"custom_run": "true", "server_run": "invalid"},
                          "BSA": {"automation_bsa_run": "true"}})
        self.assertEqual(resolve_run_profile(config).suites, ("BSA",))
        config["BSA"]["automation_bsa_run"] = "invalid"
        with self.assertRaisesRegex(ValueError, "automation_bsa_run"):
            resolve_run_profile(config)
        config["AUTOMATION"]["custom_run"] = "false"
        with self.assertRaisesRegex(ValueError, "server_run"):
            resolve_run_profile(config)
        config["AUTOMATION"]["server_run"] = "false"
        self.assertEqual(resolve_run_profile(config).profile, "default")

    def test_legacy_config_and_key_precedence(self):
        config = configparser.ConfigParser()
        config.read_dict({"AUTOMATION": {"config_enabled_for_automation_run": "true"}})
        self.assertIsNone(resolve_run_profile(config))
        flags = config["AUTOMATION"]
        flags["config_enabled_for_custom_run"] = "false"
        self.assertTrue(resolve_run_profile(config).custom)
        flags["custom_run"] = "false"
        self.assertFalse(resolve_run_profile(config).custom)
        flags["config_enabled_for_automation_run"] = "false"
        flags["custom_run"] = "true"
        self.assertTrue(resolve_run_profile(config).custom)
