# SystemReady Band Execution Environment and Configuration User Guide

## Overview

This guide provides details on the SR band Execution Environment and configuration-based feature integrated into the SystemReady-band image.

Execution Environment is used to run manually only a desired selected test suites, and with a configuration file the test suite run can be customized with required parameter.
The configuration file can also be used to selectively enable/disable individual test suites in automation run. This allows for flexible and targeted testing.

---

## Configuration File

The configuration file is an INI-style file located at a predefined path in the image, typically:

- **Linux**: `/mnt/acs_tests/config/acs_run_config.ini`
- **UEFI**: `fsx:\acs_tests\config\acs_run_config.ini`

See the [shipped acs_run_config.ini](../common/config/acs_run_config.ini) for all suite switches and their defaults, including `automation_vbsa_run` under `[VBSA]`.

### Choosing a run

Set the three switches under `[AUTOMATION]`. Before tests start, the UEFI console
prints the run name and `INFO: Selected suites:` so you can confirm your choice.

| custom_run | server_run | virtual_run | Selected suites |
|---|---|---|---|
| true | ignored | ignored | Only the enabled suites; BSA and vBSA can both be selected. |
| false | false | false | BSA, SCT, SCRT and FWTS. |
| false | true | false | BSA, SBSA, SCT, SCRT, FWTS, SBMR-IB, SBMR-OOB, BBSR-SCT, BBSR-FWTS and BBSR-TPM. |
| false | false | true | Virtual: vBSA, SCT, SCRT and FWTS. |
| false | true | true | Invalid: no suites run. |

Default, Server and Virtual runs also launch the standalone PCIe Option ROM audit if its UEFI app is present. Custom runs skip the audit; it has no individual suite switch.

In Custom mode, the SRS verdict covers only the suites you enable, not full platform compliance. Unselected suites and OS checks do not count. For example, selecting only BSA makes BSA the only suite that must pass.

Use the existing BBSR boot entry to run the extension; selecting Server does not reboot into it automatically.
Run SBMR-OOB on a separate host and collect its logs in `acs_results/sbmr/sbmr_out_of_band_logs/`.


### Flow Diagram (Conceptual)

```text
+-------------------------------------+
|         START AUTOMATION           |
+-------------------------------------+
              |
              v
+-------------------------------+
| Read config file (if exists) |
+-------------------------------+
              |
              v
+-----------------------------------------------+
| Is custom_run true?                           |
+----------------------+------------------------+
       YES              |           NO
        |               |           |
        v               |           v
+--------------------------+   +----------------------------+
| Parse individual test    |   | Read server/virtual flags  |
| suite flags and options  |   | Run the selected preset    |
+--------------------------+   +----------------------------+
        |                                   |
        v                                   v
+------------------------------+   +------------------------------+
|  run enabled tests and       |   |Execute default test commands |
|  generated commands          |   |                              |
+------------------------------+   +-------------------------------+
```


---

## SR Execution Environment

The grub menu is updated to provide two more options for execution environment.
On boot, users are presented with the following GRUB menu:

```
Linux Boot
SystemReady band ACS (Automation)
BBSR Compliance (Automation)
UEFI Execution Environment
Linux Execution Environment
Set Virtual Address Map
```
---

- Linux Boot - Boots into the default Linux environment.
- SystemReady band ACS (Automation) - Initiates the automation flow.
- BBSR Compliance (Automation) -  - Launches the BBSR-specific testing environment.
- UEFI Execution Environment - Allows manual execution of UEFI-based test suites using the config file.
- Linux Execution Environment - Allows manual execution of Linux-based test suites using the config file. 
- Set Virtual Address Map - Technical option for configuring memory map behavior in UEFI.

## SystemReady band ACS (Automation) Flow

When selecting **SystemReady band ACS (Automation)**, the following behavior occurs:

1. A **timer** is initiated. If no key is pressed, ACS uses the configuration already on the image.
2. During this timer period, if the user **presses any key**, the system will:
   - Launch the `Parser.efi` application.
   - Allow the user to **view, edit, and update** the configuration file.
3. On exiting `Parser.efi`:
   - The system checks the flag `custom_run`.
   - If `true`: The automation runs only **enabled test suites** based on config parameters (commands are generated from config).
   - If `false`: The system runs the selected preset using default suite commands.

---

## Behavior of Linux Execution Environment and UEFI Execution Environment

- **UEFI Execution Environment**
  - Enters UEFI Shell with similar behavior to Linux Execution Environment.
  - Users can run UEFI test suites (like SCT, SCRT) manually.
  - Help/guidance is displayed in the shell to inform how to execute commands using config.

- **Linux Execution Environment**
  - Boots into Linux shell where users can manually execute test suites.
  - The system reads the config file and allows manual control over which test suites to run based on the enabled sections and their parameters.
  - A help or run-guide is displayed to assist users in running the appropriate commands.

---

## Manual Execution Instructions (Linux Execution Environment / UEFI Execution Environment)

- Users can manually view/edit the config file using:
  - `acs_tets/parser/Parser.efi` (UEFI shell)
  - `vi acs_tests/config/acs_run_config.ini` or any text editor in Linux
- Once configured:
  - **Run test suites manually** using the generated command structure as per config parameters.

---
