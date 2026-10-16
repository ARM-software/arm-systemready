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

echo -off

for %i in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 then
    if exist FS%i:\acs_results_template\acs_results then
        FS%i:
        cd FS%i:\acs_results_template\acs_results
        goto RunVbsa
    endif
endfor

:RunVbsa
# We are here means vbsa.nsh is invoked from SystemReady Automation
if "%1" == "true" then
    FS%i:
    acs_tests\parser\Parser.efi -vbsa
    if "%automation_vbsa_run%" == "" then
        echo "automation_vbsa_run variable does not exist"
        goto Done
    endif
    if "%automation_vbsa_run%" == "false" then
        echo "************ VBSA is disabled in config file (acs_run_config.ini) ************"
        goto Done
    endif
endif
if not exist uefi then
    mkdir uefi
endif
cd uefi
if not exist temp then
    mkdir temp
endif

if "%1" == "" then
    FS%i:
    acs_tests\parser\Parser.efi -vbsa
    echo "UEFI EE VBSA Command: %VbsaCommand% -f VbsaTempResults.log"
    FS%i:\acs_tests\vbsa\%VbsaCommand% -f VbsaTempResults.log
    goto VbsaEE
endif

if exist FS%i:\acs_tests\vbsa\Vbsa.efi then
    if exist VbsaResults.log then
        echo "VBSA ACS is already run."
        echo "Press any key to start VBSA ACS execution from the beginning."
        echo "WARNING: Ensure you have backed up the existing logs."
        FS%i:\acs_tests\bbr\SCT\stallforkey.efi 10
        if %lasterror% == 0 then
            rm -q VbsaResults_previous_run.log
            cp -r VbsaResults.log VbsaResults_previous_run.log
            rm -q VbsaResults.log
            goto VbsaRun
        endif
        goto Done
    endif

:VbsaRun
    if "%1" == "false" then
        echo "VBSA Command: Vbsa.efi -f VbsaTempResults.log"
        FS%i:\acs_tests\vbsa\Vbsa.efi -f VbsaTempResults.log
    else
        if "%VbsaCommand%" == "" then
            echo "VbsaCommand variable does not exist, running default command Vbsa.efi"
            FS%i:\acs_tests\vbsa\Vbsa.efi -f VbsaTempResults.log
        else
            echo "VBSA Command: %VbsaCommand% -f VbsaTempResults.log"
            FS%i:\acs_tests\vbsa\%VbsaCommand% -f VbsaTempResults.log
        endif
    endif
    stall 200000

:VbsaEE
    if exist VbsaTempResults.log then
        cp VbsaTempResults.log VbsaResults.log
        cp VbsaTempResults.log temp/
        rm VbsaTempResults.log
        reset
    else
        echo "There may be issues writing VBSA logs. Please save the console output."
    endif
else
    echo "Vbsa.efi not present"
endif
:Done
