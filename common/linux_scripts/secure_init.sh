#!/bin/sh

# @file
# Copyright (c) 2021-2026, Arm Limited or its affiliates. All rights reserved.
# SPDX-License-Identifier : Apache-2.0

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


# securityfs does not get automounted
#Already mounted on Yocto Linux
/bin/mount -t securityfs securityfs /sys/kernel/security

# Following modules are built into Yocto image and shipped
# as loadable in buildroot build.
if ! grep -qi "yocto" /proc/version ; then
  echo "Loading TPM kernel modules..."
  insmod /lib/modules/tpm_tis.ko
  insmod /lib/modules/tpm_tis_spi.ko
  insmod /lib/modules/tpm_tis_i2c_cr50.ko
  insmod /lib/modules/spi-tegra210-quad.ko
fi

# Add the YOCTO_FLAG variable
YOCTO_FLAG="/mnt/yocto_image.flag"

run_config=
if [ ! -f "$YOCTO_FLAG" ]; then
  # Only attach a profile to the secure boot if that profile selected BBSR.
  # The dedicated BBSR menu remains usable independently of the run presets.
  run_plan=$(python3 /mnt/acs_tests/parser/Parser.py --run-plan) || exit 1
  case " $run_plan " in
    *" BBSR-SCT "*|*" BBSR-FWTS "*|*" BBSR-TPM "*) run_config=/mnt/acs_tests/config/acs_run_config.ini ;;
  esac
  case "${run_plan%% *}" in
    custom) custom_run=True ;;
    legacy) custom_run=$(python3 /mnt/acs_tests/parser/Parser.py -automation) ;;
    *) custom_run=False ;;
  esac
fi

bbsr_enabled() {
  [ "$custom_run" = True ] || return 0
  case " $run_plan " in
    *" $1 "*) return 0 ;;
    *) return 1 ;;
  esac
}

# give linux time to finish initializing disks
sleep 5

if [ "$(which mokutil)" != "" ]; then
  SB_STATE=`mokutil --sb-state`
  echo $SB_STATE
  if [ "$SB_STATE" = "SecureBoot enabled" ]; then
    echo "The system is in SecureBoot mode"
  else
    echo "WARNING: The System is not in SecureBoot mode"
  fi
fi

# Add the YOCTO_FLAG variable
YOCTO_FLAG="/mnt/yocto_image.flag"
RESULTS_DIR="/mnt/acs_results_template/acs_results"

mkdir -p $RESULTS_DIR/bbsr/fwts

# FWTS test execution

if [ -f  /bin/bbsr_fwts_tests.ini ]; then
  test_list=`cat /bin/bbsr_fwts_tests.ini | grep -v "^#" | awk '{print $1}' | xargs`
  if [ -f "$YOCTO_FLAG" ]; then
    # Drop tpm2 for DT systems as these tests are ACPI checks
    test_list=$(printf '%s\n' $test_list | grep -vw tpm2 | xargs)
    echo "Test Executed are $test_list"
    echo "SystemReady devicetree band ACS v3.1.3" > $RESULTS_DIR/bbsr/fwts/FWTSResults.log
    fwts `echo $test_list` -f -r stdout >> $RESULTS_DIR/bbsr/fwts/FWTSResults.log
  else
    if ! bbsr_enabled BBSR-FWTS; then
      echo "**************BBSR FWTS disabled in config file*******************"
    else
        echo "Test Executed are $test_list"
        echo "SystemReady band ACS v3.1.1" > $RESULTS_DIR/bbsr/fwts/FWTSResults.log
        fwts `echo $test_list` -f -r stdout >> $RESULTS_DIR/bbsr/fwts/FWTSResults.log
    fi
  fi

  sync /mnt
  sleep 5
fi

# TPM2 tests execution
if [ -f "$YOCTO_FLAG" ] || bbsr_enabled BBSR-TPM; then
  mkdir -p $RESULTS_DIR/bbsr/tpm2
  if [ -f /sys/kernel/security/tpm0/binary_bios_measurements ]; then
    echo "TPM2: dumping PCRs and event log"
    cp /sys/kernel/security/tpm0/binary_bios_measurements /tmp
    tpm2_eventlog /tmp/binary_bios_measurements > $RESULTS_DIR/bbsr/tpm2/eventlog.log
    echo "  Event log: $RESULTS_DIR/bbsr/tpm2/eventlog.log"
    tpm2_pcrread > $RESULTS_DIR/bbsr/tpm2/pcr.log
    echo "  PCRs: $RESULTS_DIR/bbsr/tpm2/pcr.log"
    rm /tmp/binary_bios_measurements
    if grep -q "pcrs:" "$RESULTS_DIR/bbsr/tpm2/eventlog.log"; then
        echo "PCR reg entry found at the end of eventlog, comparing eventlog vs pcr "
        #TPM2 logs event log v/s tpm.log check
        python3 /bin/verify_tpm_measurements.py $RESULTS_DIR/bbsr/tpm2/pcr.log $RESULTS_DIR/bbsr/tpm2/eventlog.log | tee $RESULTS_DIR/bbsr/tpm2/verify_tpm_measurements.log
    else
        echo "PCR reg entry not found at the end of event log, eventlog vs pcr comparision not possible "
    fi
    sync /mnt
    sleep 5
  else
     echo "TPM event log not found at /sys/kernel/security/tpm0/binary_bios_measurements"
  fi
else
  echo "***************** BBSR TPM is disabled in config file************************"
fi

# Run edk2 test parser for DT BBSR SCT
if [ -f "$YOCTO_FLAG" ]; then
  # EDK2 test parser
  if [ -d "$RESULTS_DIR/bbsr/sct_results" ]; then
    echo "Running edk2-test-parser tool "
    mkdir -p $RESULTS_DIR/edk2-test-parser
    cd /usr/bin/edk2-test-parser
    ./parser.py --md $RESULTS_DIR/edk2-test-parser/edk2-test-parser-bbsr.log --config BBSR.yaml $RESULTS_DIR/bbsr/sct_results/Overall/Summary.ekl $RESULTS_DIR/bbsr/sct_results/Sequence/BBSR.seq > /dev/null 2>&1
    cd -
    echo "edk2-test-parser run completed"
    sync /mnt
    sleep 5
  else
    echo "BBSR SCT result does not exist, cannot run edk2-test-parser tool"
  fi
fi

# Ensure system information is available before parsing BBSR results. Reuse an
# existing dmidecode file; otherwise collect it because the secureboot flow
# exits before the normal Linux dump.
LINUX_DUMP_DIR="$RESULTS_DIR/linux_dump"
DMIDECODE_LOG="$LINUX_DUMP_DIR/dmidecode.txt"

if [ -s "$DMIDECODE_LOG" ]; then
  echo "Using existing dmidecode log at $DMIDECODE_LOG"
else
  mkdir -p "$LINUX_DUMP_DIR"
  echo "Collecting dmidecode for BBSR results"
  dmidecode > "$DMIDECODE_LOG" 2>&1
fi

# ACS log parser run

echo "Running acs log parser tool "
if [ -d "$RESULTS_DIR" ]; then
  if [ -d "$RESULTS_DIR/acs_summary" ]; then
      rm -r $RESULTS_DIR/acs_summary
  fi
  /usr/bin/log_parser/main_log_parser.sh "$RESULTS_DIR" /mnt/acs_tests/config/acs_config.txt /mnt/acs_tests/config/system_config.txt /mnt/acs_tests/config/acs_waiver.json ${run_config:+"$run_config"}
  # Creating config directory in the results (secure flow)
  mkdir -p "$RESULTS_DIR/acs_summary/config"
  # Copy waiver and system config into results
  if [ -f /mnt/acs_tests/config/acs_waiver.json ]; then
    cp /mnt/acs_tests/config/acs_waiver.json "$RESULTS_DIR/acs_summary/config/"
  fi
  if [ -f /mnt/acs_tests/config/system_config.txt ]; then
    cp /mnt/acs_tests/config/system_config.txt "$RESULTS_DIR/acs_summary/config/"
  fi
  # SR's parser archives the INI it actually used. A manual BBSR boot may have no profile.
  if [ -f "$YOCTO_FLAG" ] && [ -f /mnt/acs_tests/config/acs_run_config.ini ]; then
    cp /mnt/acs_tests/config/acs_run_config.ini "$RESULTS_DIR/acs_summary/config/"
  fi
  # Copying systemready-commit.log into result directory
  if [ -f /mnt/acs_tests/systemready-commit.log ]; then
    cp /mnt/acs_tests/systemready-commit.log "$RESULTS_DIR/acs_summary/config/"
  fi
  # Copying acs_config.txt into result directory
  if [ -f /mnt/acs_tests/config/acs_config.txt ]; then
    cp /mnt/acs_tests/config/acs_config.txt "$RESULTS_DIR/acs_summary/config/"
  fi

  echo "Please wait acs results are syncing on storage medium."
  sync /mnt
  sleep 60
fi

#init.sh will print BBSR run completed.
#echo "ACS test run completed"  
exit 0
