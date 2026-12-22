# genericarm64 loads qcom_q6v5_pas from the initramfs; remoteproc requests
# its firmware before the rootfs is mounted, so ship it in the initramfs too.
PACKAGE_INSTALL:append = " linux-firmware-qcom-x1e80100"
