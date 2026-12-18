# Choose which ACS suites to run

Edit the `[AUTOMATION]` section of `acs_run_config.ini`:

- Leave all three switches false for BSA, SCT, SCRT and FWTS.
- For Server or Virtual, turn on just `server_run` or `virtual_run`. Individual suite switches do not change a preset.
- For your own selection, turn on `custom_run` and enable only the suites you want. Both platform switches are ignored.

The UEFI console prints the selected suites before tests start. See [Choosing a run](SystemReady_Execution_Environment_and_Config_Guide.md#choosing-a-run) for each suite list.

## Table of Contents

- [Modify before the build](#modify-before-the-build)

- [Modify before ACS run after build](#modify-before-acs-run-after-the-build)

- [Modify during the ACS run](#modify-during-the-acs-run)

---

## Modify before the build.

- To modify the acs_run_config.ini before building.

- Goto systemready repo /common/config.

- Edit acs_run_config.ini file to enable or disable the testsuits.

---

## Modify before ACS run after the build

- One can use kpartx to modify acs_run_config.ini before the acs run.

- Use the following commands

- "sudo kpartx -a -v <image-path>"
- "sudo mount /dev/mapper/<created-loop> /<mount-point>"
- Edit `<mount-point>/acs_tests/config/acs_run_config.ini` on the boot partition.
- "sudo umount /<mount-point>"
- "sudo kpartx -d -v <image-path>"

---

## Modify during the ACS run

- Boot into ACS image go to UEFI shell (choose "SystemReady band ACS (Automation)"  in grub and press escape to enter uefi shell).

- Enter the path where ACS image is booted (eg: FS0://).

- On the mapped boot filesystem, run `edit \acs_tests\config\acs_run_config.ini`. Press Ctrl+S to save and Ctrl+Q to quit.

---
