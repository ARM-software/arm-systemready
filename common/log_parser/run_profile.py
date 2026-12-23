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
"""Resolve an SR run configuration for both suite execution and reporting."""

import argparse
import configparser
from dataclasses import dataclass


SUITE_OPTIONS = {
    "BSA": ("BSA", "automation_bsa_run"),
    "VBSA": ("VBSA", "automation_vbsa_run"),
    "SBSA": ("SBSA", "automation_sbsa_run"),
    "SCT": ("SCT", "automation_sct_run"),
    "SCRT": ("SCRT", "automation_scrt_run"),
    "FWTS": ("FWTS", "automation_fwts_run"),
    "SBMR-IB": ("SBMR", "automation_sbmr_in_band_run"),
    "SBMR-OOB": ("SBMR", "automation_sbmr_out_of_band_run"),
    "BBSR-SCT": ("BBSR_SCT", "automation_bbsr_sct_run"),
    "BBSR-FWTS": ("BBSR_FWTS", "automation_bbsr_fwts_run"),
    "BBSR-TPM": ("BBSR_TPM", "automation_bbsr_tpm_run"),
}

BBSR_SUITES = ("BBSR-SCT", "BBSR-FWTS", "BBSR-TPM")

PRESETS = {
    "default": ("BSA", "SCT", "SCRT", "FWTS"),
    "virtual": ("VBSA", "SCT", "SCRT", "FWTS"),
    "server": ("BSA", "SBSA", "SCT", "SCRT", "FWTS", "SBMR-IB", "SBMR-OOB", *BBSR_SUITES),
}

@dataclass(frozen=True)
class RunProfile:
    profile: str
    suites: tuple

    @property
    def custom(self):
        return self.profile == "custom"

    def includes_result(self, suite):
        return suite in self.suites or (not self.custom and suite not in SUITE_OPTIONS)


def _flag(config, section, key):
    value = config.get(section, key, fallback="false").strip().lower()
    if value not in ("true", "false"):
        raise ValueError(f"[{section}] {key} must be true or false")
    return value == "true"


def resolve_run_profile(config):
    """Return None for legacy archives so their existing assessment is preserved."""
    old_custom = "config_enabled_for_custom_run"
    if not any(config.has_option("AUTOMATION", key) for key in ("custom_run", old_custom, "server_run", "virtual_run")):
        # An automation-only INI predates the profile feature.
        return None

    # Keep archived INIs readable; an explicit custom_run always wins.
    custom_key = next((key for key in ("custom_run", "config_enabled_for_automation_run", old_custom)
                       if config.has_option("AUTOMATION", key)), "custom_run")
    custom = _flag(config, "AUTOMATION", custom_key)
    if custom:
        profile = "custom"
        suites = tuple(suite for suite, option in SUITE_OPTIONS.items() if _flag(config, *option))
    else:
        server, virtual = (_flag(config, "AUTOMATION", key) for key in ("server_run", "virtual_run"))
        if server and virtual:
            raise ValueError("server_run and virtual_run cannot both select an automatic preset")
        profile = "server" if server else "virtual" if virtual else "default"
        suites = PRESETS[profile]
    return RunProfile(profile, suites)


def read_run_profile(path):
    """Read the run configuration archived with the logs."""
    config = configparser.ConfigParser(interpolation=None)
    try:
        with open(path, encoding="utf-8") as stream:
            config.read_file(stream)
    except FileNotFoundError:
        return None
    except (configparser.Error, OSError) as exc:
        raise ValueError(f"Cannot read run configuration {path}: {exc}") from exc
    return resolve_run_profile(config)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    args = parser.parse_args()
    try:
        run = read_run_profile(args.config)
    except ValueError as exc:
        parser.error(str(exc))
    if run is not None:
        print(run.profile, *run.suites)
