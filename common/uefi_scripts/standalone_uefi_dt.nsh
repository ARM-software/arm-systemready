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

echo -off

# Find the ACS results volume before opening application logs.
for %s in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 then
    if exist FS%s:\acs_results_template\acs_results then
        FS%s:
        cd FS%s:\acs_results_template\acs_results
        goto StandaloneRun
    endif
endfor

echo "ERROR: ACS results directory not found. Standalone UEFI applications skipped."
goto Done

:StandaloneRun
# Run the Capsule dump.
if not exist app_output then
    mkdir app_output
endif
if exist app_output then
    cd app_output
    if exist CapsuleApp_FMP_protocol_info.log and exist CapsuleApp_ESRT_table_info.log then
        echo "CapsuleApp already run"
    else
        if exist FS%s:\acs_tests\app\CapsuleApp.efi then
            echo "Running capsule app dump"
            FS%s:\acs_tests\app\CapsuleApp.efi -P > CapsuleApp_FMP_protocol_info.log
            FS%s:\acs_tests\app\CapsuleApp.efi -E > CapsuleApp_ESRT_table_info.log
        else
            echo "ERROR: CapsuleApp.efi not present in FS%s:\acs_tests\app"
        endif
    endif
else
    echo "ERROR: Unable to create the app_output results directory."
endif

cd FS%s:\acs_results_template\acs_results
if not exist uefi_dump then
    mkdir uefi_dump
endif
if not exist uefi_dump then
    echo "ERROR: Unable to create the uefi_dump results directory."
    goto Done
endif
cd uefi_dump

# Run the EBBR profile table dump.
if exist FS%s:\acs_tests\app\UefiDump.efi then
    echo "Running UefiDump standalone app"
    FS%s:\acs_tests\app\UefiDump.efi
else
    echo "ERROR: UefiDump.efi not present in FS%s:\acs_tests\app"
endif

# Run the FF-A compliance test.
if exist FS%s:\acs_tests\app\FfaComplianceTest.efi then
    echo "Running FfaComplianceTest standalone app"
    FS%s:\acs_tests\app\FfaComplianceTest.efi
else
    echo "ERROR: FfaComplianceTest.efi not present in FS%s:\acs_tests\app"
endif

:Done
