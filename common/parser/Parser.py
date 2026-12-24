#!/usr/bin/env python3
# Copyright (c) 2025-2026, Arm Limited or its affiliates. All rights reserved.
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

import configparser
import argparse
import re
from pathlib import Path
import sys

# The log parser is beside this directory in the source tree and installed under /usr/bin on the image.
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "log_parser"), "/usr/bin/log_parser"]
from run_profile import PRESETS, SUITE_OPTIONS, resolve_run_profile


# Linux VBSA coverage runs through /bin/bsa, which accepts BSA rule IDs.
# Translate configured VBSA rule IDs to the BSA rules providing equivalent
# Linux coverage, as listed in sysarch-acs v26.03_VBSA_1.0.0:
# docs/vbsa/arm_vbsa_testcase_checklist.md.
VBSA_TO_BSA_RULES = {
    'V_L1MM_01': ('B_MEM_04',),
    'V_L1MM_02': ('B_MEM_03',),
    'V_L1PR_02': ('B_PER_08',),
}

# Linux VBSA tests run through /bin/bsa. The VBSA ACS Linux instructions require
# these BSA rules to be excluded from every Linux VBSA run. so they are always added to the skip list.
# Reference: sysarch-acs v26.03_VBSA_1.0.0, docs/vbsa/README.md.
VBSA_LINUX_MANDATORY_SKIP_RULES = (
    'B_REP_1',
    'B_IEP_1',
    'B_PCIe_11',
    'B_MEM_06',
)


def translate_vbsa_rule_ids(rule_ids, option_name):
    """Translate VBSA rule IDs for the Linux BSA runner."""
    translated = []
    seen = set()

    for rule in (item.strip() for item in rule_ids.split(',')):
        if not rule:
            continue

        mapped_rules = VBSA_TO_BSA_RULES.get(rule)
        if mapped_rules is None:
            if rule.startswith('V_'):
                print(
                    f"Warning: no Linux BSA mapping for VBSA rule {rule} "
                    f"in {option_name}",
                    file=sys.stderr,
                )
                continue
            mapped_rules = (rule,)

        for mapped_rule in mapped_rules:
            if mapped_rule not in seen:
                translated.append(mapped_rule)
                seen.add(mapped_rule)

    return ','.join(translated)

def read_config(config_file):
    try:
        config = configparser.ConfigParser()
        config.read(config_file)
        return config
    except Exception as e:
        print(f"Error reading configuration file: {e}")
        return None

def process_bsa(config):
    if not config.getboolean('BSA', 'automation_bsa_run', fallback=False):
        print("BSA section is disabled or missing.")
        return []

    cmd = ['/bin/bsa']
    level = config.get('BSA', 'bsa_level', fallback=None)
    skip = config.get('BSA', 'bsa_skip_rules', fallback=None)
    verbose = config.get('BSA', 'bsa_verbose', fallback=None)

    #if modules:
    #    cmd.append(f'-m {modules}')
    #if tests:
    #    cmd.append(f'-t {",".join(tests.split(","))}')
    if level:
        cmd.append(f'-l {level}')
    if skip:
        cmd.append(f'--skip {skip}')
    if verbose:
        cmd.append(f' -v {verbose}')

    return cmd

def process_sbsa(config):
    if not config.getboolean('SBSA', 'automation_sbsa_run', fallback=False):
        print("SBSA section is disabled or missing.")
        return []

    cmd = ['/bin/sbsa']
    level = config.get('SBSA', 'sbsa_level', fallback=None)
    skip = config.get('SBSA', 'sbsa_skip_rules', fallback=None)
    verbose = config.get('SBSA', 'sbsa_verbose', fallback=None)

   # if modules:
   #     cmd.append(f'-m {modules}')
   # if tests:
   #     cmd.append(f'-t {",".join(tests.split(","))}')
    if level:
        cmd.append(f'-l {level}')
    if skip:
        cmd.append(f'--skip {skip}')
    if verbose:
        cmd.append(f' -v {verbose}')

    return cmd

def process_vbsa(config):
    if not config.getboolean('VBSA', 'automation_vbsa_run', fallback=False):
        print("VBSA section is disabled or missing.")
        return []

    # VBSA Linux coverage uses the BSA application and driver.
    cmd = ['/bin/bsa']
    level = config.get('VBSA', 'vbsa_level', fallback=None)
    selected_rules = config.get('VBSA', 'vbsa_select_rules', fallback='').strip()
    skip = config.get('VBSA', 'vbsa_skip_rules', fallback='').strip()
    verbose = config.get('VBSA', 'vbsa_verbose', fallback=None)
    if level:
        cmd.append(f'-l {level}')
    if selected_rules:
        translated_rules = translate_vbsa_rule_ids(
            selected_rules, 'vbsa_select_rules'
        )
        if translated_rules:
            cmd.append(f'-r {translated_rules}')
    skip_rules = list(VBSA_LINUX_MANDATORY_SKIP_RULES)
    if skip:
        translated_skip = translate_vbsa_rule_ids(skip, 'vbsa_skip_rules')
        for rule in translated_skip.split(','):
            if rule and rule not in skip_rules:
                skip_rules.append(rule)
    cmd.append(f'--skip {",".join(skip_rules)}')
    if verbose:
        cmd.append(f'-v {verbose}')
    return cmd

def process_fwts(config):
    if not config.getboolean('FWTS', 'automation_fwts_run', fallback=False):
        print("FWTS section is disabled or missing.")
        return []

    cmd = ['fwts']

    module = config.get('FWTS', 'fwts_modules', fallback=None)
    if module:
        cmd.append(f'{module}')

    return cmd

def check_section_enable(config, section, enabled_key):
    if not config:
        print("Configuration not loaded properly.")
        return None

    if section not in config:
        print(f"Section {section} is missing in the configuration file.")
        return False

    enabled = config.getboolean(section, enabled_key, fallback=False)
    return enabled


DT_OPTIONS = {
    "AUTOMATION": {"custom_run", "custom_run_flag"},
    "SCT": {"automation_sct_run", "sct_sequence_file"},
    "BSA": {"automation_bsa_run", "bsa_modules", "bsa_level", "bsa_select_rules",
            "bsa_skip_rules", "bsa_verbose"},
    "PFDI": {"automation_pfdi_run"},
    "POST_SCRIPTS": {"automation_post_scripts_run"},
}


def read_dt_config(path):
    """Read the editor's ASCII or UTF-16LE file with the same limits as Parser.efi."""
    with Path(path).open("rb") as stream:
        data = stream.read(65537)
    if len(data) > 65536:
        raise ValueError("configuration exceeds 64 KiB")
    encoding = "utf-16" if data.startswith(b"\xff\xfe") else "utf-8-sig"
    text = data.decode(encoding).replace("\r\n", "\n")
    if re.search(r"[^\t\n -~]", text):
        raise ValueError("unsupported characters in DT configuration")

    config = configparser.ConfigParser(interpolation=None, delimiters=("=",), default_section="")
    config.SECTCRE = re.compile(r"\[(?P<header>[^]]+)\]$")
    # The firmware accepts one key/value per line and trims surrounding whitespace.
    config.read_string("\n".join(line.strip() for line in text.split("\n")))
    if any(
        section not in DT_OPTIONS or set(config[section]) - DT_OPTIONS[section]
        for section in config.sections()
    ):
        raise ValueError("unknown DT section or setting")
    return config


def dt_linux_settings(config):
    """Return the two Linux switches followed by validated BSA arguments."""
    automation = config["AUTOMATION"]
    legacy = "custom_run_flag" in automation
    if legacy and "custom_run" in automation:
        raise ValueError("duplicate custom run setting")
    true, false = ("1", "0") if legacy else ("true", "false")

    def enabled(section, key):
        value = config.get(section, key, fallback=false).lower()
        if value not in (true, false):
            raise ValueError(f"{key} must be {true} or {false}")
        return value == true

    master = "custom_run_flag" if legacy else "custom_run"
    if master not in automation:
        raise ValueError("missing custom_run")
    selected = {section: enabled(section, f"automation_{section.lower()}_run")
                for section in DT_OPTIONS if section != "AUTOMATION"}
    if not enabled("AUTOMATION", master):
        return ["true", "true"]

    settings = [str(selected["BSA"]).lower(), str(selected["POST_SCRIPTS"]).lower()]
    if selected["BSA"]:
        # The Linux BSA application has no module filter.
        rules = r"B_[A-Za-z0-9_]+(?:,B_[A-Za-z0-9_]+)*"
        for key, flag, pattern in (("bsa_level", "-l", "1"),
                                   ("bsa_select_rules", "-r", rules),
                                   ("bsa_skip_rules", "--skip", rules),
                                   ("bsa_verbose", "-v", "[1-5]")):
            value = config.get("BSA", key, fallback="")
            if not value:
                continue
            if len(value) > 255 or not re.fullmatch(pattern, value):
                print(f"Invalid {key}. Using the BSA default for this option.", file=sys.stderr)
                continue
            settings.extend((flag, value))
    return settings


def main():
    parser = argparse.ArgumentParser(description='Config parser')
    parser.add_argument('-bsa', action='store_true', help='Process BSA section')
    parser.add_argument('-sbsa', action='store_true', help='Process SBSA section')
    parser.add_argument('-vbsa', action='store_true', help='Process VBSA section')
    parser.add_argument('-fwts', action='store_true', help='Process FWTS section')
    parser.add_argument('-automation', action='store_true', help='Process generic section')

    parser.add_argument('--dt', metavar='FILE', help='Read DT Linux suite switches and BSA arguments')
    parser.add_argument('--run-plan', action='store_true', help='Print the platform and effective suite selection')
    parser.add_argument('-automation_bsa_run', action='store_true', help='Check if BSA is enabled')
    parser.add_argument('-automation_sbsa_run', action='store_true', help='Check if SBSA is enabled')
    parser.add_argument('-automation_vbsa_run', action='store_true', help='Check if VBSA is enabled')
    parser.add_argument('-automation_fwts_run', action='store_true', help='Check if FWTS is enabled')
    parser.add_argument('-automation_bbsr_fwts_run', action='store_true', help='Check if BBSR FWTS is enabled')
    parser.add_argument('-automation_bbsr_tpm_run', action='store_true', help='Check if BBSR TPM is enabled')
    parser.add_argument('--config', default='/mnt/acs_tests/config/acs_run_config.ini', help='Path to the config file')
    parser.add_argument('-automation_sbmr_in_band_run', action='store_true', help='Check if SBMR is enabled')
    parser.add_argument('-sbmr_level', action='store_true', help='Get SBMR ACS level')

    args = parser.parse_args()

    if args.dt:
        try:
            print(*dt_linux_settings(read_dt_config(args.dt)))
        except (OSError, ValueError, KeyError, configparser.Error) as exc:
            print(f"Invalid DT config ({exc}). Running default configuration.", file=sys.stderr)
            print("true true")
        return

    config = read_config(args.config)
    if config is None:
        parser.exit(1)
    try:
        run = resolve_run_profile(config)
    except ValueError as exc:
        parser.error(str(exc))

    if args.run_plan:
        if run is not None:
            print(run.profile, *run.suites)
        elif config.getboolean('AUTOMATION', 'config_enabled_for_automation_run', fallback=False):
            print('legacy', *(suite for suite, option in SUITE_OPTIONS.items()
                              if config.getboolean(*option, fallback=False)))
        else:
            print('legacy', *PRESETS['default'])
    elif args.bsa:
        cmd = process_bsa(config)
        if cmd:
            print(' '.join(cmd))
    elif args.sbsa:
        cmd = process_sbsa(config)
        if cmd:
            print(' '.join(cmd))
    elif args.vbsa:
        cmd = process_vbsa(config)
        if cmd:
            print(' '.join(cmd))
    elif args.fwts:
        cmd = process_fwts(config)
        if cmd:
            print(' '.join(cmd))
    elif args.automation:
        enabled = run.custom if run else check_section_enable(config, 'AUTOMATION', 'config_enabled_for_automation_run')
        print(enabled)
    elif args.automation_bsa_run:
        enabled = check_section_enable(config, 'BSA', 'automation_bsa_run')
        print(enabled)
    elif args.automation_sbsa_run:
        enabled = check_section_enable(config, 'SBSA', 'automation_sbsa_run')
        print(enabled)
    elif args.automation_vbsa_run:
        enabled = check_section_enable(config, 'VBSA', 'automation_vbsa_run')
        print(enabled)
    elif args.automation_fwts_run:
        enabled = check_section_enable(config, 'FWTS', 'automation_fwts_run')
        print(enabled)
    elif args.automation_bbsr_fwts_run:
        enabled = check_section_enable(config, 'BBSR_FWTS', 'automation_bbsr_fwts_run')
        print(enabled)
    elif args.automation_bbsr_tpm_run:
        enabled = check_section_enable(config, 'BBSR_TPM', 'automation_bbsr_tpm_run')
        print(enabled)
    elif args.automation_sbmr_in_band_run:
        enabled = check_section_enable(config, 'SBMR', 'automation_sbmr_in_band_run')
        print(enabled)
    elif args.sbmr_level:
        level = config.get('SBMR', 'sbmr_level', fallback='')
        print(level)
    else:
        print("Please specify a valid command or use --help for more information.")
        return

if __name__ == '__main__':
    main()
