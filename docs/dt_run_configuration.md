# Configure SystemReady Devicetree ACS automation

The `acs_tests/config/acs_run_config_dt.ini` on the `BOOT_ACS` partition can be used to configure SCT, BSA, PFDI and post-scripts. The default **bbr/bsa** boot entry runs UEFI tests and then boots Linux. **Linux Boot** uses the saved Linux settings without opening the UEFI menu.

## Choose which suites to run

Set `custom_run` in the `[AUTOMATION]` section.

| Setting | Behaviour |
| --- | --- |
| `custom_run = false` (default) | Run standard automation with all four suites enabled and `EBBR.seq` for SCT. ACS ignores the individual suite settings. |
| `custom_run = true` | Apply the suite switches and options below. Set a switch to `true` to enable a suite or `false` to skip it. An omitted switch disables that suite. |

> With the [supplied configuration](../common/config/acs_run_config_dt.ini), changing only `custom_run` to `true` keeps SCT, BSA, PFDI and post-scripts enabled.

| Section | Switch | Applies to |
| --- | --- | --- |
| `[SCT]` | `automation_sct_run` | UEFI SCT |
| `[BSA]` | `automation_bsa_run` | BSA in both UEFI and Linux |
| `[PFDI]` | `automation_pfdi_run` | UEFI PFDI |
| `[POST_SCRIPTS]` | `automation_post_scripts_run` | Linux post-scripts |

Other DT checks, including FWTS, ethtool and block device tests, follow their usual flow. These settings do not affect the BBSR or SCMI boot entries.

## Edit the configuration

Choose one of the following methods. Changes saved on the boot partition persist across reboots.

- **Before building the image**, edit [common/config/acs_run_config_dt.ini](../common/config/acs_run_config_dt.ini) before running `get_source.sh`.
- **Before booting**, mount `BOOT_ACS`, edit `acs_tests/config/acs_run_config_dt.ini`, save the file and unmount the partition.
- **During boot**, select **bbr/bsa** in GRUB. When UEFI displays the configuration, press any key within 10 seconds to open the menu. If the timer expires, ACS uses the saved file.

### Use the UEFI menu

| Menu option | Action |
| --- | --- |
| **1. View Config** | Display the saved file. Use this option after editing to verify your changes. |
| **2. Update Config** | Edit the file. Press **F2 or ((Ctr+Q)&Y)** to save, then **F3** to return to the menu. |
| **3. Exit** | Continue automation with the saved configuration. |

## Example custom run

This example selects the manual SCT sequence and enables BSA in UEFI and Linux. It skips PFDI and post-scripts.

```ini
[AUTOMATION]
custom_run = true

[SCT]
automation_sct_run = true
sct_sequence_file = EBBR_manual.seq

[BSA]
automation_bsa_run = true
bsa_modules =
bsa_level = 1
bsa_select_rules =
bsa_skip_rules =
bsa_verbose = 3

[PFDI]
automation_pfdi_run = false

[POST_SCRIPTS]
automation_post_scripts_run = false
```

## SCT sequence and results

Set `sct_sequence_file` to `EBBR.seq` for the standard sequence or `EBBR_manual.seq` for the manual sequence. Both files are in `acs_tests/bbr/SCT/Sequence/` on `BOOT_ACS`.

> **Use the same sequence for SCT execution and results parsing.**
> If [`init.sh`](../SystemReady-devicetree-band/Yocto/meta-woden/recipes-acs/install-files/files/init.sh) passes a hardcoded `EBBR.seq` to `edk2-test-parser`, change that filename to match `sct_sequence_file`. If the script reads the sequence from the configuration, no manual update is needed.

Keep the configuration unchanged until the report is ready. When switching sequences for a later run, restart SCT from the beginning when prompted to avoid parsing previous results with the new sequence.

## BSA options

| Setting | Values |
| --- | --- |
| `bsa_modules` | UEFI only. For example, `PE,GIC`. See the supplied file for supported modules. |
| `bsa_level` | `1` for DT. |
| `bsa_select_rules` | Rule IDs to run, for example `B_PE_01,B_GIC_02`. |
| `bsa_skip_rules` | Rule IDs to skip, for example `B_PE_02`. |
| `bsa_verbose` | `1` (most verbose) to `5` (errors only). The supplied value is `3`. |

Leave filters blank to use BSA defaults. Use comma-separated lists without spaces. Limit each list to 255 characters and each Linux rule list to 20 IDs.

## Configuration errors

- An unreadable file or invalid switch value causes ACS to use standard automation. This can re-enable suites you intended to skip.
- An unsupported SCT sequence name falls back to `EBBR.seq`. If the selected file is missing from the image, UEFI stops automation and displays the missing filename.
- An invalid BSA option uses the default for that option. The other valid settings still apply.

--------------
*Copyright (c) 2026, Arm Limited and Contributors. All rights reserved.*
