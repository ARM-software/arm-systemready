SUMMARY = "UEFI Shell Application"
DESCRIPTION = "This recipe builds UEFI Shell Application"

require recipes-acs/edk2-firmware/edk2-firmware-rev.bb

PROVIDES:remove = "virtual/uefi-firmware"
PROVIDES:remove = "virtual/bootloader"

LICENSE = "CLOSED"
COMPATIBLE_MACHINE:genericarm64 = "genericarm64"

COMPATIBLE_HOST = "aarch64.*-linux"
EDK2_ARCH = "AARCH64"
EDK2_PLATFORM = "Shell"
EDK2_PLATFORM_DSC = "ShellPkg/ShellPkg.dsc"
EDK2_BUILD_MODE = "RELEASE"

SRC_URI += "file://Parser_app.c;subdir=edk2/ShellPkg/Application/parser \
            file://Parser.inf;subdir=edk2/ShellPkg/Application/parser"

register_config_parser() {
    if ! grep -Fq 'ShellPkg/Application/parser/Parser.inf' "${S}/ShellPkg/ShellPkg.dsc"; then
        printf '\n[Components.AARCH64]\n  ShellPkg/Application/parser/Parser.inf\n' >> "${S}/ShellPkg/ShellPkg.dsc"
    fi
}
do_patch[postfuncs] += "register_config_parser"

do_install() {
    install -d ${D}/firmware
    install ${B}/Build/${EDK2_PLATFORM}/${EDK2_BUILD_MODE}_${EDK_COMPILER}/${EDK2_ARCH}/ShellPkg/Application/Shell/Shell/OUTPUT/Shell.efi ${D}/firmware/
    install ${B}/Build/${EDK2_PLATFORM}/${EDK2_BUILD_MODE}_${EDK_COMPILER}/${EDK2_ARCH}/Parser.efi ${D}/firmware/
}
