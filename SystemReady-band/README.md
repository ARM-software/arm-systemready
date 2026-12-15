# SystemReady band ACS

## Table of Contents
- [Introduction](#introduction)
- [Latest Release details](#latest-release-details)
- [Prebuilt Images](#prebuilt-images)
- [Steps to Manually Build Image](#steps-to-manually-build-image)
- [Image Directory Structure](#image-directory-structure)
- [Details and Functionalities of the Image](#details-and-functionalities-of-the-image)
  - [Grub Menu & Compliance Run](#grub-menu--compliance-run)
  - [ACS configs file](#acs-configs-file)
  - [Log Parser scripts](#log-parser-scripts)
    - [Standard Formatted Result](#standard-formatted-result)
    - [Waiver application process](#waiver-application-process)
- [Verification on Arm Neoverse N2 reference design](#verification-on-arm-neoverse-n2-reference-design)
  - [Software stack and Model](#software-stack-and-model)
  - [Model run command](#model-run-command)
- [Current Limitations](#current-limitations)
- [Security Implication](#security-implication)
- [License](#license)
- [Feedback, contributions, and support](#feedback-contributions-and-support)

## Introduction
SystemReady band is a band of system compliance in the Arm SystemReady program that ensures interoperability of Arm based servers with standard operating systems and hypervisors.

SystemReady band compliant platforms must implement a minimum set of hardware and firmware features that an operating system can depend on to deploy the operating system image. 

The SystemReady band compliance and testing requirements are specified in the [Arm SystemReady Requirements Specification (SRS)](https://developer.arm.com/documentation/den0109/latest)

## Latest Release details
 - Release version: v3.1.1
 - Quality: EAC
 - The latest pre-built release of ACS is available for download here: [v26.03_3.1.1](prebuilt_images/v26.03_3.1.1)
 - The compliance suite is not a substitute for design verification.
 - To review the ACS logs, Arm licensees can contact Arm directly through their partner managers.
 - **Image Test Suite details**

| Test Suite                                                                                   | Test Suite Tag / Commit                                      | Specification Version |
|----------------------------------------------------------------------------------------------|--------------------------------------------------------------|-----------------------|
| [Base System Architecture (BSA)](https://github.com/ARM-software/sysarch-acs)                | v26.03_BSA_1.2.1                                             | BSA v1.2              |
| [Server Base System Architecture (SBSA)](https://github.com/ARM-software/sysarch-acs)        | v26.03_SBSA_8.0.1                                            | SBSA v8.0             |
| [Base Boot Requirements (BBR)](https://github.com/ARM-software/bbr-acs)                      | ce75ea6407b373a6db0357f0957eee9eadbe5e45                     | BBR v2.1              |
| [Base Boot Security Requirements (BBSR)](https://github.com/ARM-software/bbr-acs)            | ce75ea6407b373a6db0357f0957eee9eadbe5e45                     | BBSR v1.3             |
| [UEFI Self Certification Tests (UEFI-SCT)](https://github.com/tianocore/edk2-test)           | 346be4f87d085646abdde22b3e50505b5929c43c                     |                       |
| [Firmware Test Suite (FWTS)](http://kernel.ubuntu.com/git/hwe/fwts.git)                      | v26.01.00                                                    |                       |
| [Server Base Manageability Requirements (SBMR)](https://github.com/ARM-software/sbmr-acs)    | v26.03_SBMR_2.1.0                                            | SBMR v2.1             |

 - **Image Component details**

| Component                                                                   | Version           |
|-----------------------------------------------------------------------------|-------------------|
| [Linux Kernel](https://github.com/torvalds/linux.git)                       | v6.12             |
| [EDK2](https://github.com/tianocore/edk2.git)                               | edk2-stable202511 |


### Prebuilt Images
- Prebuilt images for each release are available in the prebuilt_images folder.To access the prebuilt_images, click [prebuilt_images](prebuilt_images/).
- The prebuilt images are archived after compression to the .xz format. On Linux, use the xz utility to uncompress the image <br />
  `xz -d  systemready_acs_live_image.img.xz` <br />
   On Windows, use the 7zip or a similar utility.
- If you choose to use the prebuilt image, skip the build steps and navigate to the [Verification on Arm Neoverse N2 reference design](#verification-on-arm-neoverse-n2-reference-design).

### Steps to Manually Build Image

#### Prerequisites
Before starting the ACS build, ensure that the following requirements are met:
 - Ubuntu 20.04 or later LTS with at least 32GB of free disk space.
 - Use bash shell.
 - You must have **sudo** privilege to install tools required for build.
 - Install `git` using `sudo apt install git`
 - `git config --global user.name "Your Name"` and `git config --global user.email "Your Email"` must be configured.

#### Code download
- To build a release version of the code, checkout the main branch with the appropriate release [tag](https://github.com/ARM-software/arm-systemready/tags).
- To build the latest version of the code with bug fixes and new features, use the main branch.

#### Build Steps
1. Clone the arm-systemready repository <br />
 `git clone https://github.com/ARM-software/arm-systemready.git`

2. Navigate to the SystemReady band directory <br />
 `cd arm-systemready/SystemReady-band`

3. Run get_source.sh to download all related sources and tools for the build. Provide the sudo permission when prompted <br />
 `./build-scripts/get_source.sh` <br />

4. (Optional) To use custom secure boot keys instead of the generated defaults, set `KEYS_DIR` to the directory containing your key files. Required files are: `NullPK.auth`, `TestPK1.auth`, `TestPK1.crt`, `TestPK1.der`, `TestPK1.key`, `TestKEK1.auth`, `TestKEK1.crt`, `TestKEK1.der`, `TestKEK1.key`, `TestDB1.auth`, `TestDB1.crt`, `TestDB1.der`, `TestDB1.key`, `TestDBX1.auth`, `TestDBX1.crt`, `TestDBX1.der`, `TestDBX1.key`. If `KEYS_DIR` is unset or incomplete, the build generates default test keys. For key generation guidance, see the [Secure Boot Test Key Generation Guide](https://github.com/tianocore/edk2-test/blob/master/uefi-sct/Doc/UserGuide/SecureBootTestKeyGenerationAndSetupGuide.md). <br />
   - `KEYS_DIR` may be defined in `common/config/systemready-band-source.cfg` or overridden by the environment variable.
   - `KEYS_DIR` must be an absolute path. Relative paths are not supported.
   - Example: `KEYS_DIR=/absolute/path/to/your/keys`
   - If all required files already exist in `KEYS_DIR`, the build reuses them and skips regeneration.
   - Complete `KEYS_DIR` content is required for partner-provided or production key workflows. <br />

5. To start the build of the ACS live image, execute the below step <br />
 `./build-scripts/build-systemready-band-live-image.sh`

6. If all the above steps are successful, then the  bootable image will be available at <br />
   `/path-to-arm-systemready/SystemReady-band/output/systemready_acs_live_image.img.xz`

Note: The image is generated in a compressed (.xz) format. The image must be uncompressed before it is used.<br />

The SystemReady ACS source build includes TPM CRB-over-Arm-FF-A
support. See the [TPM FF-A backport notes](../docs/TPM_FFA_Backport.md)
for implementation details and platform validation steps.

#### Build output
This image comprise of single FAT file system partition recognized by UEFI: <br />
- 'BOOT_ACS' <br />
  Approximate size: 640 MB <br />
  contains bootable applications and test suites. <br />
  contains a 'acs_results_template' directory which stores logs of the automated execution of ACS.


## Image Directory Structure
```
├── EFI
│   └── BOOT
│       ├── Shell.efi
│       ├── bbsr_startup.nsh
│       ├── bootaa64.efi
│       ├── grub.cfg
│       ├── startup_ee.nsh
│       └── startup.nsh
|
├── acs_tests
│   ├── app
│   │   ├── CapsuleApp.efi
│   │   ├── PcieOptionRomArchAudit.efi
│   │   └── standalone_uefi.nsh
│   ├── bbr
│   │   ├── SCT
│   │   ├── ScrtStartup.nsh
│   │   ├── SctStartup.nsh
│   │   └── bbsr_SctStartup.nsh
│   ├── bbsr-keys
│   │   ├── NullPK.auth
│   │   ├── TestDB1.auth
│   │   ├── TestDB1.der
│   │   ├── TestDBX1.auth
│   │   ├── TestDBX1.der
│   │   ├── TestKEK1.auth
│   │   ├── TestKEK1.der
│   │   ├── TestPK1.auth
│   │   └── TestPK1.der
│   ├── bsa
│   │   ├── Bsa.efi
│   │   ├── bsa.nsh
│   │   └── sbsa
│   |       |── Sbsa.efi
│   │       └── sbsa.nsh
│   ├── config
│   │   ├── acs_config.txt
│   │   ├── acs_run_config.ini
│   │   └── system_config.txt
│   ├── debug
│   │   └── debug_dump.nsh
│   └── parser
│      ├── parser.nsh
│      ├── Parser.py
│      └── Parser.efi
├── acs_results_template
├── Image
└── ramdisk-buildroot.img
```
- EFI/BOOT contains the uefi automation startup scripts and grub related files
  - Shell.efi - uefi shell executable
  - bbsr_startup.nsh - bbsr uefi test startup file
  - bootaa64.efi - grub executable
  - grub.cfg - grub config file
  - startup.nsh - uefi automation run startup file
  - startup_ee.nsh - uefi execution environment startup file
- acs_tests contains executable files and configs related for test suites
  - app directory contains CapsuleApp.efi, PcieOptionRomArchAudit.efi, and standalone_uefi.nsh
  - app/standalone_uefi.nsh runs the CapsuleApp information dump and PCIe option ROM architecture audit after the debug dump, including when the debug dump is skipped. CapsuleApp logs are written to acs_results_template/acs_results/app_output. The PCIe audit log is written to acs_results_template/acs_results/uefi_dump/PcieOptionRomArchAudit.log.
  - bbr directory contains SCT related bianries and sequence files
  - bbsr-keys contains cryptographic keys for secure boot and testing secure firmware updates
  - bsa directory contains bsa uefi executable for bsa compliance
  - bsa/sbsa directory contains sbsa uefi executable for bsa compliance
  - config directory contains system, acs related config files
  - debug directory contains script to gather debug information
  - parser directory contains uefi parser executable and python parser script to parse acs_config file
- acs_results will contain result logs of various test suite run
- Image - Linux kernel image file, also contains linux test suites and processing scripts
  - /init.sh - linux automation script
  - /usr/bin/secure_init.sh - linux automation script for bbsr
  - /usr/bin/fwts - fwts executable
  - /lib/modules/bsa_acs.ko  - BSA Linux test kernel module
  - /bin/bsa  - BSA Linux app
  - /lib/modules/sbsa_acs.ko  - SBSA Linux test kernel module
  - /bin/sbsa  - SBSA Linux app
  - /usr/bin/edk2-test-parser - SCT results parser
  - /usr/bin/device_driver_sr.sh - device driver script
  - /usr/bin/log_parser - directory containing results post processing script
- ramdisk-buildroot.img - ram disk file

## Details and Functionalities of the Image

### Grub Menu & Compliance Run
```
 │ Linux Boot                                    │
 │*SystemReady band ACS (Automation)             │
 │ BBSR Compliance (Automation)                  │
 │ UEFI Execution Environment                    │
 │ Linux Execution Environment                   │
 │ Linux Boot with SetVirtualAddressMap enabled  |
```
 - **Linux Boot** : This option will boot the ACS Linux kernel and run the default Linux tool (linux debug dump, fwts, linux bsa, linux sbsa (if selected))
   - noacs command line parameter: Edit the Linux Boot grub menu option and add **noacs** at the end of Linux Boot grub menu option, to boot into ACS Linux kernel without running the default Linux test suites.
   - initcall_blacklist=psci_checker command line parameter: Edit the Linux Boot grub menu option and add **initcall_blacklist=psci_checker** to skip default linux psci_checker tool.
 - **SystemReady band ACS (Automation)**: The default GRUB entry reads `acs_run_config.ini`. The UEFI console shows the run name and selected suites before the tests start.
 - **UEFI Execution Environment** : This option is introduced to manually run the selective UEFI test suites like SCT, BSA and SBSA with desired configuration.
 - **Linux Execution Environment** : This option is introduced to manually run the selective Linux test suites like FWTS, BSA and SBSA with desired configuration
   For more details on the Execution Environment and acs run config, refer to the [SystemReady_Execution_Environment_and_Config_Guide](../docs/SystemReady_Execution_Environment_and_Config_Guide.md)
   - UEFI compliance run - SCT, BSA UEFI, SBSA UEFI (if selected)
   - Boots to Linux and run Linux compliance run - SBMR IB, FWTS, BSA Linux, SBSA Linux (if selected)
 - **BBSR Compliance (Automation)** : This option will run the SCT and FWTS tests required for BBSR compliance, perform a Linux secure boot, and, if a TPM is present, evaluate the measured boot log. For the verification steps of BBSR ACS, refer to the [BBSR ACS Verification](../docs/BBSR_ACS_Verification.md).
 - **Linux Boot with SetVirtualAddressMap enabled** : This option is for debug purpose, to boot ACS Linux with SetVAMap on.

### ACS configs file
- **acs_config.txt**: The file specifies the ARM specification version that the ACS tool suite complies with, and this information is included in the **System_Information** table of the **ACS_Summary.html** report.

- **acs_run_config.ini**: Leave all three `[AUTOMATION]` switches off to run BSA, SCT, SCRT and FWTS. Turn on only `server_run` or only `virtual_run` for its preset. To pick suites individually, turn on `custom_run`; it ignores both platform switches. See [Choosing a run](../docs/SystemReady_Execution_Environment_and_Config_Guide.md#choosing-a-run) for the suite lists.
 
- **system_config.txt**: The file is used to collect below system information which is required for **ACS_Summary.html** report, It is recommned to fill this information before running the ACS image for complaince.
   - FW source code: Unknown
   - Flashing instructions: Unknown
   - product website: Unknown
   - Tested operated Systems: Unknown
   - Testlab assistance: Unknown

### Log Parser scripts
- The scripts will parse the results generated by various test suite tools and consolidate them into JSON files. These JSON files will adhere to a standard format, maintaining a consistent structure for all test suites
- Also for easier intrepretation, results will also be captured in HTML format.

#### Standard Formatted Result
- The JSON and HTML formatted results are present in /acs_results/**acs_summary**  folder.

#### Waiver application process
- Please follow the [waiver application guide](https://github.com/ARM-software/arm-systemready/blob/main/docs/waiver_guide.md) on details of waiver application to acs results
- Template of waiver.json can be found [here](https://github.com/ARM-software/arm-systemready/blob/main/docs/example_waiver.json)

## Verification on Arm Neoverse N2 reference design
Note: UEFI EDK2 setting for "Console Preference": The default is "Graphical". When that is selected, Linux output will goes to the graphical console (HDMI monitor). To force serial console output, you may change the "Console Preference" to "Serial".

### Software stack and Model
Follow the steps mentioned in [RD-N2 platform software user guide](https://neoverse-reference-design.docs.arm.com/en/latest/platforms/rdn2.html) to obtain RD-N2 FVP.

#### Prerequisites
sudo permission is required for  building RD-N2 software stack.

#### For software stack build instructions, follow BusyBox Boot link under Supported Features by RD-N2 platform software stack section in the same guide
Note: After the download of software stack code, please do the below changes before starting the build steps.<br />
RD-N2 should be built with the GIC changes as mentioned below as applicable.<br />
- If the system supports LPIs (Interrupt ID > 8192) then firmware should support installation of handler for LPI interrupts.
    - If you are using edk2, change the ArmGic driver in the ArmPkg to support installation of handler for LPIs.
    - Add the following in \<path to RDN2 software stack\>/uefi/edk2/ArmPkg/Drivers/ArmGic/GicV3/ArmGicV3Dxe.c
>        - After [#define ARM_GIC_DEFAULT_PRIORITY  0x80]
>          +#define ARM_GIC_MAX_NUM_INTERRUPT 16384
>        - Change this in GicV3DxeInitialize function.
>          -mGicNumInterrupts      = ArmGicGetMaxNumInterrupts (mGicDistributorBase);
>          +mGicNumInterrupts      = ARM_GIC_MAX_NUM_INTERRUPT;


### Model run command
1. Set the environment variable 'MODEL' <br />
  `export MODEL=<absolute path to the RD-N2 FVP binary/FVP_RD_N2>`

3. Launch the RD-N2 FVP with the pre-built image with the following command <br />
  `cd /path to RD-N2_FVP platform software/model-scripts/rdinfra/platforms/rdn2` <br />
  `./run_model.sh -v /path-to-systemready-acs-live-image/systemready_acs_live_image.img`

**Note: When verifying ACS on hardware, ensure that ACS image is not in two different boot medias (USB, NVMe drives etc) attached to the device.**


Known limitations:<br />
On FVP models, with versions previous to 11.15.23, during the execution of the UEFI-SCT suite, the following behavior is observed:

1. Execution of the 'UEFIRuntimeServices' tests may cause the test execution on FVP to stall and become non-responsive.
The message displayed prior to this stall would be either “System may reset after 1 second…” or a print associated with 'SetTime' tests.

The FVP execution must be terminated and restarted by running the run_model.sh script to continue with the execution of the tests.
The execution continues from the test that is next in sequence of the test prior to FVP stall.

2. It may appear that the test execution has stalled with the message “Waiting for few seconds for signal …” displayed on the console.
This is expected behavior and the progress of tests will continue after a 20-minute delay.


## Current Limitations

### BSA and SBSA

#### Exerciser dependent rules

Validating the compliance of certain PCIe rules defined in the BSA specification require the PCIe end-point generate specific stimulus during the runtime of the test. Examples of such stimulus are  P2P, PASID, ATC, etc. The tests that requires these stimuli are grouped together in the exerciser module. The exerciser layer is an abstraction layer that enables the integration of hardware capable of generating such stimuli to the test framework.
The details of the hardware or Verification IP which enable these exerciser tests platform specific and are beyond the scope of this document.
The ACS image does not allow customizations, hence, the exerciser module is not included in the ACS image. To enable exerciser tests for greater coverage of PCIe rules, please refer to [SYSARCH-ACS Exerciser Guide](https://github.com/ARM-software/sysarch-acs/blob/main/docs/pcie/Exerciser.md) Or contact your Arm representative for details.

Below exerciser capabilities are required by exerciser test.
- MSI-X interrupt generation.
- Incoming Transaction Monitoring(order, type).
- Initiating transactions from and to the exerciser.
- Ability to check on BDF and register address seen for each configuration address along with access type.

|APIs                         |Description                                                                   |Affected tests          |
|-----------------------------|------------------------------------------------------------------------------|------------------------|
|pal_pcie_dev_p2p_support     |Return 0 if the test system PCIe supports peer to peer transaction, else 1    |856, 857                |
|pal_pcie_is_cache_present    |Return 1 if the test system supports PCIe address translation cache, else 0   |852                     |
|pal_pcie_get_legacy_irq_map  |Return 0 if system legacy irq map is filled, else 1                           |850                     |

#### SBSA Test 803 (Check ECAM Memory accessibility)

- The execution time depends on the system PCIe hierarchy. On systems with multiple ECAMs, this test can take longer to complete, which is expected. Please wait until the test completes.

#### PCIe rule PCI_MM_03 - temporarily skipped in ACS runs

- On some systems, PCIe rule PCI_MM_03 triggers exceptions during BAR memory access. To avoid interrupting automation and custom runs, this rule is temporarily skipped in the ACS image. The issue is tracked in https://github.com/ARM-software/sysarch-acs/issues/282.


## Security Implication
Arm SystemReady band ACS test suite may run at higher privilege level. An attacker may utilize these tests as a means to elevate privilege which can potentially reveal the platform security assets. To prevent the leakage of Secure information, it is strongly recommended that the ACS test suite is run only on development platforms. If it is run on production systems, the system should be scrubbed after running the test suite.

## License
SystemReady ACS is distributed under Apache v2.0 License.

## Feedback, contributions, and support
 - For feedback, use the GitHub Issue Tracker that is associated with this repository.
 - For support, send an email to support-systemready-acs@arm.com with details.
 - Arm licensees can contact Arm directly through their partner managers.
 - Arm welcomes code contributions through GitHub pull requests.

--------------

*Copyright (c) 2022-2026, Arm Limited and Contributors. All rights reserved.*

