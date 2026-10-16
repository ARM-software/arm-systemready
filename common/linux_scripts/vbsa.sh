#!/bin/sh

# @file
# Copyright (c) 2026, Arm Limited or its affiliates. All rights reserved.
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

LOG_DIR="/mnt/acs_results_template/acs_results"

# Parse config file
automation_enabled="`python3 /mnt/acs_tests/parser/Parser.py -automation`"
if [ "$automation_enabled" == "True" ]; then
    vbsa_command="`python3 /mnt/acs_tests/parser/Parser.py -vbsa`"
    vbsa_enabled="`python3 /mnt/acs_tests/parser/Parser.py -automation_vbsa_run`"
fi

# Linux VBSA Execution
echo "Running Linux VBSA tests"
if [ "$automation_enabled" == "True" ] && [ "$vbsa_enabled" == "False" ]; then
    echo "********* VBSA is disabled in config file **************"
else
    mkdir -p ${LOG_DIR}/linux
    if [ -f /lib/modules/bsa_acs.ko ]; then
        if ! grep -q '^bsa_acs ' /proc/modules; then
            insmod /lib/modules/bsa_acs.ko
        fi
        echo "SystemReady band ACS v3.1.1" > ${LOG_DIR}/linux/VbsaResultsApp.log
        if [ "$automation_enabled" == "False" ]; then
            /bin/bsa --skip B_REP_1,B_IEP_1,B_PCIe_11,B_MEM_06 >> ${LOG_DIR}/linux/VbsaResultsApp.log
        else
            $vbsa_command >> ${LOG_DIR}/linux/VbsaResultsApp.log
        fi
        dmesg | sed -n 'H; /PE_INFO/h; ${g;p;}' > ${LOG_DIR}/linux/VbsaResultsKernel.log
        sync /mnt
        sleep 5
        echo "Linux VBSA test Execution - Completed"
    else
        echo "Error: BSA kernel Driver is not found. Linux VBSA tests cannot be run."
    fi
fi
