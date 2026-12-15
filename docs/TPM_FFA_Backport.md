# TPM CRB over Arm FF-A backport to Linux 6.12

This document describes the upstream backports that add TPM CRB over Arm FF-A
support to Linux **6.12** for ACPI TPM2 Start Method `0x0f` (15). It also covers
the build integration, kernel configuration, and userspace updates to
**FWTS 26.09.00** and **tpm2-tools 5.8**.

## Kernel changes

The initial TPM FF-A series entered Linux 6.15. Linux 6.16 added direct-message
v2 support. Both message formats are included here, with the FF-A transport
prerequisites needed for discovery, UUID routing and FF-A 1.2 negotiation.
The property-publication race fix ensures the TPM driver can inspect partition
properties during probe. Partition bookkeeping also handles multiple service
UUIDs sharing a partition ID and firmware that advertises the host partition.

`get_source.sh` applies the
[patch series](../SystemReady-band/patches/linux-6.12-tpm-ffa/series) in order
after the ACS patches when `LINUX_KERNEL_VERSION=6.12`. Upstream authorship
and commit IDs are preserved. The final multi-UUID patch includes Linux 6.12
compatibility changes, documented in its commit message.

| Upstream commit, in application order | Change |
| --- | --- |
| [`6fe437cfe2cd`](https://github.com/torvalds/linux/commit/6fe437cfe2cdc797b03f63b338a13fac96ed6a08) | firmware: arm_ffa: Fix the race around setting ffa_dev->properties |
| [`b7c9f32614f1`](https://github.com/torvalds/linux/commit/b7c9f32614f17c76ab26b8ee0109c868d7e054fe) | firmware: arm_ffa: Replace UUID buffer to standard UUID format |
| [`8768972cbbea`](https://github.com/torvalds/linux/commit/8768972cbbeacd673f09dc1f8e198e03ccfa9f52) | firmware: arm_ffa: Align sync_send_receive{,2} function prototypes |
| [`3c3d6767466e`](https://github.com/torvalds/linux/commit/3c3d6767466ea316869c9f2bdd976aec8ce44545) | firmware: arm_ffa: Refactor addition of partition information into XArray |
| [`2f622a8b0722`](https://github.com/torvalds/linux/commit/2f622a8b0722d332a2a149794a3add47bc9bdcf3) | firmware: arm_ffa: Handle the presence of host partition in the partition info |
| [`46dcd68aacca`](https://github.com/torvalds/linux/commit/46dcd68aaccac0812c12ec3f4e59c8963e2760ad) | firmware: arm_ffa: Unregister the FF-A devices when cleaning up the partitions |
| [`84968e32d301`](https://github.com/torvalds/linux/commit/84968e32d301f80bd37fa8d4f370528b714bdc2f) | firmware: arm_ffa: Helper to check if a partition can receive REQUEST2 messages |
| [`910cc1acc9b4`](https://github.com/torvalds/linux/commit/910cc1acc9b42186db586c2fa9b48de34d651e7b) | firmware: arm_ffa: Add support for passing UUID in FFA_MSG_SEND2 |
| [`4c46a471be12`](https://github.com/torvalds/linux/commit/4c46a471be12216347ba707f8eadadbf5d68e698) | firmware: arm_ffa: Fix the missing entry in struct ffa_indirect_msg_hdr |
| [`9fac08d9d985`](https://github.com/torvalds/linux/commit/9fac08d9d9855fbb49bf2342c964ad3d861bfafe) | firmware: arm_ffa: Upgrade FF-A version to v1.2 in the driver |
| [`eb93f0734ef1`](https://github.com/torvalds/linux/commit/eb93f0734ef1bc5657313bfb55cda58763363603) | tpm_crb: ffa_tpm: Implement driver compliant to CRB over FF-A |
| [`e0ad11e703e6`](https://github.com/torvalds/linux/commit/e0ad11e703e6f771ae1566e19e49380b4467818d) | tpm_crb: Clean-up and refactor check for idle support |
| [`6a457548030d`](https://github.com/torvalds/linux/commit/6a457548030d51dfe0342049475ff33269010eb4) | ACPICA: Add start method for ARM FF-A |
| [`9afb9eaa9f7e`](https://github.com/torvalds/linux/commit/9afb9eaa9f7e22c238150c69ddb859c723aad6d1) | tpm_crb: Add support for the ARM FF-A start method |
| [`da086d4e7282`](https://github.com/torvalds/linux/commit/da086d4e7282477fc0d907550dacb8f7be3af3c7) | Documentation: tpm: Add documentation for the CRB FF-A interface |
| [`a85b55ee64a5`](https://github.com/torvalds/linux/commit/a85b55ee64a5da58c6e2c69e2648023189210eae) | tpm_ffa_crb: access tpm service over FF-A direct message request v2 |
| [`8d67b79bcc96`](https://github.com/torvalds/linux/commit/8d67b79bcc96f85cbd8c16a64e6e8899d5be522c) | tpm_crb_ffa: use dev_xx() macro to print log |
| [`ecc1ca9185c3`](https://github.com/torvalds/linux/commit/ecc1ca9185c377822c66cbf61ecfed914455d884) | tpm_crb: ffa_tpm: fix/update comments describing the CRB over FFA ABI |
| [`be61da938576`](https://github.com/torvalds/linux/commit/be61da938576671c664382a059f961d7b4b2fc41) | firmware: arm_ffa: Allow multiple UUIDs per partition to register SRI callback |

The kernel configuration fragment requests these built-in drivers so they are
available at boot without staging additional modules in the ramdisk:

```text
CONFIG_TCG_TPM=y
CONFIG_TCG_CRB=y
CONFIG_ARM_FFA_TRANSPORT=y
CONFIG_TCG_ARM_CRB_FFA=y
```

`CONFIG_ACPI=y` and `CONFIG_ARM_FFA_SMCCC=y` must also survive `olddefconfig`.
Firmware must expose a TPM FF-A service with UUID
`17b862a4-1806-4faf-86b3-089a58353861`; setting the ACPI start method alone
does not provide that service. See the
[upstream driver documentation](https://www.kernel.org/doc/html/v6.16/security/tpm/tpm_ffa_crb.html)
and [Arm DEN0138](https://developer.arm.com/documentation/den0138/latest/).

## Userspace changes

The Buildroot 2022.08.1 package patches select FWTS 26.09.00 and tpm2-tools
5.8, with SHA-256 hashes computed from the downloaded source archives and
license files. tpm2-tools now installs its license from `docs/LICENSE`.
TSS remains at the baseline version **3.1.0**; FF-A transport is implemented
in the kernel and accessed through the existing TSS device TCTI.

FWTS 26.09.00 accepts TPM2 Start Method 15 and checks its parameter length.
It already contains the dmicheck table-boundary fix, so the fetch script copies
that local patch only for older FWTS versions. The separate ACS conditional
failure-to-warning patch is retained. FWTS uses `--disable-werror` when built.
