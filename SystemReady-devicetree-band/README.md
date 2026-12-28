# SystemReady-devicetree band ACS

## Table of Contents
- [Introduction](#introduction)
- [Latest Release details](#latest-release-details)
- [Prebuilt Images](#prebuilt-images)
- [Steps to Manually Build Image](#steps-to-manually-build-image)
- [Image Directory Structure](#image-directory-structure)
- [Details and Functionalities of the Image](#details-and-functionalities-of-the-image)
  - [Grub Menu & Compliance Run](#grub-menu--compliance-run)
  - [ACS configuration files](#acs-configuration-files)
  - [Log Parser scripts](#log-parser-scripts)
    - [Standard Formatted Result](#standard-formatted-result)
    - [Waiver application process](#waiver-application-process)
- [Verification on Open-Source FVP](#verification-on-open-source-fvp)
  - [Software stack and Model](#software-stack-and-model)
  - [Model run command](#model-run-command)
- [Current Limitations](#current-limitations)
- [Security Implication](#security-implication)
- [License](#license)
- [Feedback, contributions, and support](#feedback-contributions-and-support)

## Introduction
SystemReady-devicetree band is a band of system compliance in the Arm SystemReady program. This compliance is for devices in the IoT edge sector that are built around SoCs based on the Arm A-profile architecture. It ensures interoperability with embedded Linux and other embedded operating systems.

SystemReady-devicetree band compliant platforms implement a minimum set of hardware and firmware features that an operating system can depend on to deploy the operating system image.

The SystemReady-devicetree band compliance and testing requirements are specified in the [Arm SystemReady Requirements Specification (SRS)](https://developer.arm.com/documentation/den0109/latest)

## Latest Release details
 - Release version: v3.1.3
 - Quality: EAC
 - The latest pre-built release of SystemReady-devicetree band ACS is available for download here: [v26.10_3.1.3](prebuilt_images/v26.10_3.1.3)
 - The compliance suite is not a substitute for design verification.
 - To review the ACS logs, Arm licensees can contact Arm directly through their partner managers.

> **SystemReady-devicetree-band Image details**

 - Test Suite details

| Test Suite                                                                                   | Test Suite Tag/Commit                                        | Specification Version |
|----------------------------------------------------------------------------------------------|--------------------------------------------------------------|-----------------------|
| [Base System Architecture (BSA)](https://github.com/ARM-software/sysarch-acs)                | 307dc5fcfc06476450051724fbed8713a77d6755                     | BSA v1.2              |
| [Base Boot Requirements (BBR)](https://github.com/ARM-software/bbr-acs)                      | v26.03_EBBR_2.2.3                                            | EBBR v2.2, BBR v2.1   |
| [Base Boot Security Requirements (BBSR)](https://github.com/ARM-software/bbr-acs)            | 29a6f10467c01b5c1146adb754d3f3db8d886779                     | BBSR v1.3             |
| [UEFI Self Certification Tests (UEFI-SCT)](https://github.com/tianocore/edk2-test)           | 346be4f87d085646abdde22b3e50505b5929c43c                     |                       |
| [Firmware Test Suite (FWTS)](http://kernel.ubuntu.com/git/hwe/fwts.git)                      | v26.01.00                                                    |                       |
| [Platform Fault Detection Interface (PFDI)](https://github.com/ARM-software/sysarch-acs)     | v26.03_PFDI_0.9.0                                            | PFDI v1.0-BETA        |
| [System Control and Management Interface (SCMI)](https://gitlab.arm.com/tests/scmi-tests)    | dd65898c866d47f5c46bcf3c619835428bd44af6                     | SCMI v3.2             |

- Component details

| Component                                                                   | Version           |
|-----------------------------------------------------------------------------|-------------------|
| [Linux Kernel](https://git.yoctoproject.org/linux-yocto/)                   | v7.2.2             |
| [EDK2](https://github.com/tianocore/edk2.git)                               | edk2-stable202511 |
| [DT bindings source](https://cdn.kernel.org/pub/linux/kernel/v7.x/)         | v7.2.3            |


### Prebuilt images
- Prebuilt images for each release are available in the prebuilt_images folder.To access the prebuilt_images, click : [prebuilt_images](prebuilt_images/)
- The prebuilt images are archived after compression to the .xz format. On Linux, use the xz utility to uncompress the image <br />
  `xz -d systemready-dt_acs_live_image.wic.xz`. <br />
   On Windows, use the 7zip or a similar utility.
- If you choose to use the prebuilt image, skip the build steps, and navigate to the "Verification" section below.
  
### Steps to Manually Build Image

#### Prerequisites
Before starting the ACS build, ensure that the following requirements are met:
 - Ubuntu 20.04 or later LTS with at least 16 GB of RAM and 150 GB of secondary storage.
 - Use bash shell.
 - You must have **sudo** privilege to install tools required for build.
 - Install `git` using `sudo apt install git`
 - `git config --global user.name "Your Name"` and `git config --global user.email "Your Email"` must be configured.

#### Code download
- To build a release version of the code, checkout the main branch with the appropriate release [tag](https://github.com/ARM-software/arm-systemready/tags).
- To build the latest version of the code with bug fixes and new features, use the main branch.

#### Build Steps
1. Clone the arm-systemready repository <br />
 `git clone "https://github.com/ARM-software/arm-systemready.git"`

2. Navigate to the SystemReady-devicetree band/Yocto directory <br />
 `cd arm-systemready/SystemReady-devicetree-band/Yocto`

3. Run get_source.sh to download all the related sources and tools for the build. Provide sudo permission when prompted <br />
 `./build-scripts/get_source.sh` <br />

4. (Optional) To use custom secure boot keys instead of the generated defaults, set `KEYS_DIR` to the directory containing your key files. Required files are: `NullPK.auth`, `TestPK1.auth`, `TestPK1.crt`, `TestPK1.der`, `TestPK1.key`, `TestKEK1.auth`, `TestKEK1.crt`, `TestKEK1.der`, `TestKEK1.key`, `TestDB1.auth`, `TestDB1.crt`, `TestDB1.der`, `TestDB1.key`, `TestDBX1.auth`, `TestDBX1.crt`, `TestDBX1.der`, `TestDBX1.key`. If `KEYS_DIR` is unset or incomplete, the build generates default test keys. For key generation guidance, see the [Secure Boot Test Key Generation Guide](https://github.com/tianocore/edk2-test/blob/master/uefi-sct/Doc/UserGuide/SecureBootTestKeyGenerationAndSetupGuide.md). <br />
   - `KEYS_DIR` may be defined in `common/config/systemready-dt-band-source.cfg` or overridden by the environment variable.
   - `KEYS_DIR` must be an absolute path. Relative paths are not supported.
   - Example: `KEYS_DIR=/absolute/path/to/your/keys`
   - If all required files already exist in `KEYS_DIR`, the build reuses them and skips regeneration.
   - Complete `KEYS_DIR` content is required for partner-provided or production key workflows. <br />

5. To start the build of the SystemReady-devicetree band ACS live image, execute the below step <br />
 `./build-scripts/build-systemready-dt-band-live-image.sh`

6. If the above steps are successful, the bootable image will be available at <br />
   `/path-to-arm-systemready/SystemReady-devicetree-band/Yocto/meta-woden/build/tmp/deploy/images/generic-arm64/systemready-dt_acs_live_image.wic.xz`

Note: The image is generated in a compressed (.xz) format. The image must be uncompressed before it is used.<br />

#### Build output
This image comprises of 2 FAT file system partition recognized by UEFI: <br />
- '/' <br />
  Root partition for Linux which contains test-suites to run in Linux environment. <br/>
- 'BOOT_ACS' <br />
  Approximate size: 350 MB <br />
  contains bootable applications and test suites. <br />
  contains an 'acs_results_template' directory which stores logs of the automated execution of ACS.

## Image Directory Structure

> **The directory structure corresponds to latest release image**

```
├── EFI
│   └── BOOT
│       ├── Shell.efi
│       ├── Parser.efi
│       ├── bbsr_startup.nsh
│       ├── bootaa64.efi
│       ├── grub.cfg
│       └── startup.nsh
├── acs_tests
│   ├── app
│   │   ├── capsule_update.nsh
│   │   ├── CapsuleApp.efi
│   │   ├── FfaComplianceTest.efi
│   │   ├── https_boot.nsh
│   │   ├── ledge.efi
│   │   ├── standalone_uefi.nsh
│   │   ├── UpdateVars.efi
│   │   └── UefiDump.efi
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
│   │   └── bsa_dt.flag
│   ├── pfdi
│   │   ├── pfdi.efi
│   │   ├── pfdi.nsh
│   ├── config
│   │   ├── acs_config.txt
│   │   ├── acs_run_config_dt.ini
│   │   └── system_config.txt
│   └── debug
│       ├── debug_dump.nsh
│       └── pingtest.nsh
├── acs_results_template
│       ├── acs_results
│       ├── fw
│       └── os-logs
├── Image
├── core-image-initramfs-boot-genericarm64.cpio.gz
├── ubootefi.var
└── yocto_image.flag
```
- EFI/BOOT contains the uefi automation startup scripts and grub related files
  - Shell.efi - uefi shell executable
  - `Parser.efi` reads the DT configuration and opens the UEFI configuration menu.
  - bbsr_startup.nsh - bbsr uefi test startup file
  - bootaa64.efi - grub executable
  - grub.cfg - grub config file
  - startup.nsh - uefi automation run startup file
- acs_tests contains executable files and configs related for test suites
  - app directory contains CapsuleApp.efi, UefiDump.efi, FfaComplianceTest.efi, and standalone_uefi.nsh
  - app/standalone_uefi.nsh runs the CapsuleApp information dump, EBBR profile table dump, and FF-A compliance check after the debug dump, including when the debug dump is skipped. CapsuleApp logs are written to acs_results_template/acs_results/app_output. The EBBR and FF-A logs are written to acs_results_template/acs_results/uefi_dump/ebbr_profile_table.log and FfaComplianceTest.log.
  - app/capsule_update.nsh is uefi script for capsule update
  - bbr directory contains SCT related binaries and sequence files
  - bbsr-keys contains cryptographic keys for secure boot and testing secure firmware updates
  - bsa directory contains bsa uefi executable for bsa compliance
  - pfdi directory contains pfdi uefi executable for pfdi compliance
  - `config/` contains the [ACS configuration files](#acs-configuration-files).
  - debug directory contains script to gather debug information
  - debug/pingtest.nsh is uefi script for ping test
- acs_results_template main resuts directory
  - acs_results will contain result logs of various test suite run of ACS test suite tools
  - fw  contains capsule update test logs
  - os-logs Manual os testing log needs to be put in this folder
- Image - Linux kernel image file, also contains linux test suites and processing scripts
  - /usr/bin/init.sh - linux automation script
  - `/usr/bin/Parser.py` reads the DT configuration for Linux automation.
  - /usr/bin/secure_init.sh - linux automation script for bbsr
  - /usr/bin/fwts - fwts executable
  - /lib/modules/*/kernel/bsa_acs/bsa_acs.ko  - BSA Linux test kernel module
  - /usr/bin/bsa  - BSA Linux app
  - /usr/bin/device_driver_info.sh - device driver script
  - /usr/bin/dt-validate - device tree validate tool
  - /usr/kernel-selftest/run_kselftest.sh - device tree kernel selftest
  - /usr/bin/ethtool-test.py - ethtool test script
  - /usr/bin/read_write_check_blk_devices.py - block device verification script
  - /usr/bin/edk2-test-parser - SCT results parser
  - /usr/bin/log_parser - directory containing results post processing script
- core-image-initramfs-boot-genericarm64.cpio.gz - ram disk file

### Negative capsule generation

Before the capsule-update reboot, Linux generates the negative capsule variants
`unauth.bin` and `tampered.bin` from `acs_tests/app/signed_capsule.bin` (the
partner-provided signed capsule). The variants are written to `acs_tests/app`
and the generation result is recorded in
`acs_results_template/fw/capsule_test_results.log`.

Generation uses a conservative memory estimate of twice the capsule size plus
192 MiB for Python and parsing overhead, with a minimum requirement of 256 MiB.
These are engineering safety defaults rather than values derived from a
platform-specific benchmark. Partners should validate them for their platforms
and, when necessary, override them through the
`CAPSULE_MEMORY_OVERHEAD_KIB` and `CAPSULE_MIN_MEMORY_KIB` service environment
variables. Insufficient memory or storage is reported as unsupported with
offline-generation instructions; tool, input, and other setup failures are
reported as test errors.

If the partner already provides non-empty `unauth.bin` and `tampered.bin`, they
are reused without running on-device generation. Place them beside
`signed_capsule.bin` before the run; the signed capsule is still required. The
partner or operator is responsible for ensuring that both variants were
generated from that same signed capsule; the script cannot verify provenance.
Generated variants are first written to temporary files and are published only
after both generation commands complete successfully. A controlled generation
failure before publication clears its transaction marker so offline-generated
variants can be supplied on the next run. A marker inherited from an unexpected
interruption causes the old variants to be discarded before regeneration. If
that regeneration then fails before publication, the marker is cleared as a
clean controlled failure. Partial publication retains the marker so an
incomplete pair is never trusted.

## Details and Functionalities of the Image

### Grub Menu & Compliance Run
```
 │ Linux Boot                                    │
 │*bbr/bsa                                       │
 │ BBSR Compliance (Automation)                  │
 │ SCMI Compliance                               │
```

 - **Linux Boot** : This option will boot the ACS Linux kernel and run the default Linux tool (linux debug dump, fwts, linux bsa)
   - noacs command line parameter: Edit the Linux Boot grub menu option and add **noacs** at the end of Linux Boot grub menu option, to boot into ACS Linux kernel without running the default Linux test suites.
   - initcall_blacklist=psci_checker command line parameter: Edit the Linux Boot grub menu option and add **initcall_blacklist=psci_checker** to skip default linux psci_checker tool.
 - **bbr/bsa** : This is **default** option and will run the automated compliance
   - UEFI compliance run - SCT, BSA UEFI, PFDI UEFI [Capsule Update](https://github.com/chetan-rathore/arm-systemready/blob/main/docs/Automatic_Capsule_Update_guide.md)
   - Boots to Linux and run Linux compliance run - FWTS, BSA Linux
 - **BBSR Compliance (Automation)** : This option will run the SCT and FWTS tests required for BBSR compliance, perform a Linux secure boot, and, if a TPM is present, evaluate the measured boot log. For the verification steps of BBSR ACS, refer to the [BBSR ACS Verification](../docs/BBSR_ACS_Verification.md).
 - **SCMI Compliance** runs the SCMI tests separately from DT automation.

### ACS configuration files

- `acs_tests/config/acs_run_config_dt.ini` on `BOOT_ACS` controls SCT, BSA, PFDI and post-scripts. See the [DT run configuration guide](../docs/dt_run_configuration.md) for setup and examples.

- **acs_config.txt**: The file specifies the ARM specification version that the ACS tool suite complies with, and this information is included in the **System_Information** table of the **ACS_Summary.html** report.

- **system_config.txt**: The file is used to collect below system information which is required for **ACS_Summary.html** report, this needs to be manually filled by user.
   - FW source code: Unknown
   - Flashing instructions: Unknown
   - product website: Unknown
   - Tested operated Systems: Unknown
   - Testlab assistance: Unknown
   - Total_number_of_network_controllers       # Using this flag partner can control how many N/W controller complaince needs to be checked, default all detected interfaces needs to be compliant.
   - HTTPS_BOOT_IMAGE_URL          # This flag needs be uncommented and filled with correct URL where the network boot image is hosted for complete verification of https network boot flow.

### Log Parser scripts
- The scripts will parse the results generated by various test suite tools and consolidate them into JSON files. These JSON files will adhere to a standard format, maintaining a consistent structure for all test suites
- Also for easier intrepretation, results will also be captured in HTML format.

#### Standard Formatted Result
- The JSON and HTML formatted results are present in acs_results_template/acs_results/**acs_summary**  folder.

#### Waiver application process
- Please follow the [waiver application guide](https://github.com/ARM-software/arm-systemready/blob/main/docs/waiver_guide.md) on details of waiver application to acs results
- Template of waiver.json can be found [here](https://github.com/ARM-software/arm-systemready/blob/main/docs/example_waiver.json)

## Verification on Open-Source FVP
Note: The default UEFI EDK2 setting for "Console Preference" is "Graphical". In this default setting, the Linux output goes only to the graphical console (HDMI monitor). To force serial console output, you may change "Console Preference" to "Serial".

### Software stack and Model
The U-Boot firmware and QEMU can be built with [Buildroot](https://buildroot.org/).
To download and build the firmware code, do the following:

```
git clone https://git.buildroot.net/buildroot -b 2024.08
cd buildroot
make qemu_aarch64_ebbr_defconfig
make
```

When the build completes, it generates the firmware file `output/images/flash.bin`, comprising TF-A, OP-TEE and the U-Boot bootloader.
A QEMU executable is also generated at `output/host/bin/qemu-system-aarch64`.

Specific information for this Buildroot configuration is available in the file `board/qemu/aarch64-ebbr/readme.txt`.
More information on Buildroot is available in [The Buildroot user manual](http://buildroot.org/downloads/manual/manual.html).

### Model run command
Launch the model using the following command: <br />

```
./output/host/bin/qemu-system-aarch64 \
    -bios output/images/flash.bin \
    -cpu cortex-a53 \
    -d unimp \
    -device virtio-blk-device,drive=hd1 \
    -device virtio-blk-device,drive=hd0 \
    -device virtio-net-device,netdev=eth0 \
    -device virtio-rng-device,rng=rng0 \
    -drive file=<path-to/systemready-dt_acs_live_image.wic>,if=none,format=raw,id=hd0 \
    -drive file=output/images/disk.img,if=none,id=hd1 \
    -m 1024 \
    -machine virt,secure=on \
    -monitor null \
    -netdev user,id=eth0 \
    -no-acpi \
    -nodefaults \
    -nographic \
    -object rng-random,filename=/dev/urandom,id=rng0 \
    -rtc base=utc,clock=host \
    -serial stdio \
    -smp 2
```

**Note: When verifying ACS on hardware, ensure that ACS image is not in two different boot medias (USB, NVMe drives etc) attached to the device.**

### Enabling Initcall debug prints in SystemReady-devicetree band Yocto Linux boot

Enabling initcall debug prints allows the kernel to print traces of initcall functions. This feature is not enabled by default, but manually booting Linux with initcall_debug can assist users in debugging kernel issues.
Edit the "Linux boot" boot option by pressing `e` in grub window and append the boot command with following command line options.

```
initcall_debug ignore_loglevel=1
```

Press Ctrl+x to boot the Yocto linux with initcall debug prints enabled.

## Current Limitations

### BSA
Validating the compliance of certain PCIe rules defined in the BSA specification require the PCIe end-point generate specific stimulus during the runtime of the test. Examples of such stimulus are  P2P, PASID, ATC, etc. The tests that requires these stimuli are grouped together in the exerciser module. The exerciser layer is an abstraction layer that enables the integration of hardware capable of generating such stimuli to the test framework.
The details of the hardware or Verification IP which enable these exerciser tests platform specific and are beyond the scope of this document.

The ACS image does not include the exerciser module. For details on enabling exerciser tests for additional PCIe coverage, see [BSA](https://github.com/ARM-software/bsa-acs) or contact your Arm representative.

## Security Implication
Arm SystemReady-devicetree band ACS test suite may run at higher privilege level. An attacker may utilize these tests as a means to elevate privilege which can potentially reveal the platform security assets. To prevent the leakage of Secure information, it is strongly recommended that the ACS test suite is run only on development platforms. If it is run on production systems, the system should be scrubbed after running the test suite.

## License
System Ready ACS is distributed under Apache v2.0 License.

## Feedback, contributions, and support
 - For feedback, use the GitHub Issue Tracker that is associated with this repository.
 - For support, send an email to "support-systemready-acs@arm.com" with details.
 - Arm licensees can contact Arm directly through their partner managers.
 - Arm welcomes code contributions through GitHub pull requests.

--------------

*Copyright (c) 2022-2026, Arm Limited and Contributors. All rights reserved.*
