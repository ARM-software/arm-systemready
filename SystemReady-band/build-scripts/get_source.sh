#!/usr/bin/env bash
# @file
# Copyright (c) 2021-2026, Arm Limited or its affiliates. All rights reserved.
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

TOP_DIR=`pwd`
TARGET_ARCH="aarch64"

#Get the band run from automatically
pushd ..
BAND_PATH=`pwd`
popd

. $TOP_DIR/../common/config/systemready-band-source.cfg
SYSTEMREADY_COMMIT_LOG="$TOP_DIR/output/systemready-commit.log"

export GIT_SSL_NO_VERIFY=1

get_linux_src()
{
    echo "Downloading Linux source code. Version : $LINUX_KERNEL_VERSION"
    git clone --depth 1 --branch v$LINUX_KERNEL_VERSION https://github.com/torvalds/linux.git linux-${LINUX_KERNEL_VERSION}
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download Linux source code"
        exit 1
    fi
    echo "Linux" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    URL(linux) = $(git -C "linux-${LINUX_KERNEL_VERSION}" remote get-url origin)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    commit(linux) = $(git -C "linux-${LINUX_KERNEL_VERSION}" rev-parse HEAD)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "" >> "${SYSTEMREADY_COMMIT_LOG}"

}

get_uefi_src()
{
    echo "Downloading EDK2 source code. TAG : $EDK2_SRC_VERSION"
    git clone --depth 1 --single-branch --branch $EDK2_SRC_VERSION https://github.com/tianocore/edk2.git
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download edk2 source code"
        exit 1
    fi
    pushd $TOP_DIR/edk2
    git submodule update --init
    echo "EDK2" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    URL(edk2) = $(git remote get-url origin)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    commit(edk2) = $(git rev-parse HEAD)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "" >> "${SYSTEMREADY_COMMIT_LOG}"
    popd
}

get_sysarch_acs_src()
{
    pushd $TOP_DIR/edk2
    git clone https://github.com/tianocore/edk2-libc
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download edk2 libc source code"
        exit 1
    fi
    git clone https://github.com/ARM-software/sysarch-acs.git ShellPkg/Application/sysarch-acs
    popd
}

get_cross_compiler()
{
    if [ $(uname -m) == "aarch64" ]; then
        echo "=================================================================="
        echo "aarch64 native build"
        echo "WARNING: no cross compiler needed, GCC version recommended: ${GCC_TOOLS_VERSION}"
        echo "=================================================================="
    else
        echo "Downloading cross compiler. Version : ${GCC_TOOLS_VERSION}"
        TAG=aarch64-none-linux-gnu
        mkdir -p tools
        pushd $TOP_DIR/tools
        wget $CROSS_COMPILER_URL --no-check-certificate
        if [ $? -ne 0 ]; then
            echo "Error: Failed to dowload toolchain"
            exit 1
        fi
        tar -xf arm-gnu-toolchain-${GCC_TOOLS_VERSION}-x86_64-${TAG}.tar.xz
        rm arm-gnu-toolchain-${GCC_TOOLS_VERSION}-x86_64-${TAG}.tar.xz
        popd
    fi
}

get_grub_src()
{
    echo "Downloading grub source code,Version: ${GRUB_SRC_TAG}"
    git clone -b $GRUB_SRC_TAG https://github.com/rhboot/grub2.git grub
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download Grub source code"
        exit 1
    fi
    pushd $TOP_DIR/grub
    git submodule update --init
    popd
}

get_sct_src()
{
    echo "Downloading SCT (edk2-test) source code. TAG : ${SCT_SRC_TAG}"
    git clone --single-branch https://github.com/tianocore/edk2-test
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download sct source code"
        exit 1
    fi
    pushd $TOP_DIR/edk2-test
    git checkout $SCT_SRC_TAG
    echo "BBR SCT" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    URL(edk2-test) = $(git remote get-url origin)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    commit(edk2-test) = $(git rev-parse HEAD)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "" >> "${SYSTEMREADY_COMMIT_LOG}"
    popd
}

get_linux-acs_src()
{
    echo "Downloading Arm Linux ACS source code."
    git clone https://gitlab.arm.com/linux-arm/linux-acs.git linux-acs

    pushd $TOP_DIR/linux-${LINUX_KERNEL_VERSION}
    git am $TOP_DIR/../common/patches/0001-SystemReady-Linux-${LINUX_KERNEL_VERSION}.patch
    git am $TOP_DIR/../common/patches/0001-disable-psci-checker.patch
    git am $TOP_DIR/patches/0001-usb_host_xhci_plat.patch
    # The below patch is only for linux 6.12 for resolving the USB 3.0 related crash during linux boot
    # For linux version greater than 6.12, this patch is not needed.
    git am $TOP_DIR/patches/0001-xhci-restrict-usb4-tunnel-detection.patch
    # Below patch is for 6.12 linux version.
    # For linux version greater than 6.16, this patch is not needed.
    git apply $TOP_DIR/../common/patches/0002-fix-pending-status-in-getwakeuptime.patch

    # Backport TPM CRB-over-FF-A and its transport prerequisites to 6.12.
    if [ "$LINUX_KERNEL_VERSION" == "6.12" ]; then
        local tpm_ffa_patch_dir="$TOP_DIR/patches/linux-6.12-tpm-ffa"
        local tpm_ffa_patch
        local -a tpm_ffa_patches=()
        if [ ! -f "$tpm_ffa_patch_dir/series" ] || [ ! -r "$tpm_ffa_patch_dir/series" ]; then
            echo "Error: TPM FF-A patch series is not readable: $tpm_ffa_patch_dir/series"
            exit 1
        fi
        while read -r tpm_ffa_patch || [ -n "$tpm_ffa_patch" ]; do
            [[ -z "$tpm_ffa_patch" || "$tpm_ffa_patch" == \#* ]] && continue
            if [[ ! "$tpm_ffa_patch" =~ ^[[:alnum:]][[:alnum:]_.-]*\.patch$ || \
                ! -f "$tpm_ffa_patch_dir/$tpm_ffa_patch" || \
                ! -r "$tpm_ffa_patch_dir/$tpm_ffa_patch" || \
                ! -s "$tpm_ffa_patch_dir/$tpm_ffa_patch" ]]; then
                echo "Error: Invalid or unreadable TPM FF-A patch: $tpm_ffa_patch"
                exit 1
            fi
            tpm_ffa_patches+=("$tpm_ffa_patch_dir/$tpm_ffa_patch")
        done < "$tpm_ffa_patch_dir/series"
        if [ "${#tpm_ffa_patches[@]}" -eq 0 ]; then
            echo "Error: TPM FF-A patch series contains no patches"
            exit 1
        fi
        if [[ -d "$(git rev-parse --git-path rebase-apply)" || \
            -d "$(git rev-parse --git-path rebase-merge)" ]]; then
            echo "Error: Existing Git am or rebase operation detected"
            exit 1
        fi
        if ! git am "${tpm_ffa_patches[@]}"; then
            echo "Error: Failed to apply TPM FF-A patch series; aborting"
            if ! git am --abort; then
                echo "Error: Failed to abort TPM FF-A patch series; inspect the kernel source"
            fi
            exit 1
        fi
    fi

    #apply patches to linux source
    if [ $LINUX_KERNEL_VERSION == "6.4" ]; then
        git am $TOP_DIR/../common/patches/tpm-tis-spi-Add-hardware-wait-polling.patch
    fi
    popd
}

get_bbr_acs_src()
{
    echo "Downloading Arm BBR source code."
    git clone https://github.com/ARM-software/bbr-acs.git bbr-acs
    if [ -n "$ARM_BBR_TAG" ]; then
        # TAG provided.
        echo "Checking out Arm BBR TAG: $ARM_BBR_TAG"
        git -C bbr-acs checkout $ARM_BBR_TAG
    fi
}

get_sbmr_acs_src()
{
    echo "Downloading sbmr-acs source code."
    if [ -z "$SBMR_ACS_TAG" ]; then
        git clone --depth 1 https://github.com/ARM-software/sbmr-acs sbmr-acs
        if [ $? -ne 0 ]; then
            echo "Error: Failed to download sbmr-acs source code"
            exit 1
        fi
    else
        echo "Using SBMR-ACS TAG: $SBMR_ACS_TAG"
        git clone --depth 1 --branch "$SBMR_ACS_TAG" https://github.com/ARM-software/sbmr-acs sbmr-acs
        if [ $? -ne 0 ]; then
            echo "Error: Failed to download sbmr-acs source code with tag $SBMR_ACS_TAG"
            exit 1
        fi
    fi
    pushd $TOP_DIR/sbmr-acs
    echo "SBMR ACS" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    URL(sbmr-acs) = $(git remote get-url origin)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    commit(sbmr-acs) = $(git rev-parse HEAD)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "" >> "${SYSTEMREADY_COMMIT_LOG}"
    git archive --format=tar.gz -o sbmr-acs.tar.gz HEAD
    popd
}

get_buildroot_src()
{
    echo "Downloading Buildroot source code. TAG : $BUILDROOT_SRC_VERSION"
    #git clone -b $BUILDROOT_SRC_VERSION https://git.busybox.net/buildroot/
    git clone -b $BUILDROOT_SRC_VERSION https://gitlab.com/buildroot.org/buildroot.git
    if [ $? -ne 0 ]; then
        echo "Error: Failed to download buildroot source code"
        exit 1
    fi
    pushd "$TOP_DIR/buildroot/package/fwts" || exit 1
        # Keep the dmicheck backport only for versions older than FWTS 26.09.00.
        if ! printf '%s\n' "26.09.00" "$FWTS_VERSION" | sort -V -C; then
            cp "$TOP_DIR/patches/0001-dmicheck-fix-smbios-table-size-boundary-check.patch" \
                "$TOP_DIR/buildroot/package/fwts" || exit 1
        fi
        cp "$TOP_DIR/patches/0002-fwts-downgrade-systemready-conditional-failures-to-warnings.patch" \
            "$TOP_DIR/buildroot/package/fwts" || exit 1
        echo "Applying Buildroot FWTS patch..."
        # patch buildroot config
        git apply "$TOP_DIR/../common/patches/build_fwts_version_${FWTS_VERSION}.patch" || exit 1
    popd
    pushd $TOP_DIR/buildroot
        echo "Applying Buildroot tpm2-tools patch..."
        git apply "$TOP_DIR/../common/patches/build_tpm2_tools_version_${TPM2_TOOLS_VERSION}.patch" || exit 1
        echo "Applying Buildroot SBMR-ACS patch..."
        git apply $TOP_DIR/patches/build_sbmr_acs.patch
        #This patch is to update dmidecode to v3.6 , which is a SBMR requirment.
        git apply $TOP_DIR/patches/0001-dmidecode-version-3.6.patch
    popd
}

get_efitools_src()
{
    if [ -z $EFITOOLS_SRC_TAG ]; then
        echo "Downloading EFI tools source code."
        git clone --depth 1 https://kernel.googlesource.com/pub/scm/linux/kernel/git/jejb/efitools
    else
        echo "Downloading EFI tools source code. TAG : ${EFITOOLS_SRC_TAG}"
        git clone --depth 1 --branch ${EFITOOLS_SRC_TAG} https://kernel.googlesource.com/pub/scm/linux/kernel/git/jejb/efitools
    fi
}

get_edk2-test-parser_src()
{
    echo "Downloading edk2-test-parser source code. TAG : $EDK2_TEST_PARSER_TAG"
    git clone https://git.gitlab.arm.com/systemready/edk2-test-parser.git
    pushd $TOP_DIR/edk2-test-parser/
    if [ -n "$EDK2_TEST_PARSER_TAG" ]; then
        git checkout $EDK2_TEST_PARSER_TAG
    fi
    echo "EDK2 Parser" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    URL(edk2-test-parser) = $(git remote get-url origin)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    commit(edk2-test-parser) = $(git rev-parse HEAD)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "" >> "${SYSTEMREADY_COMMIT_LOG}"
    popd
}

get_systemready_scripts()
{
    echo "Downloading systemready scripts source code. TAG : $SYS_SCRIPTS_TAG"
    git clone https://gitlab.arm.com/systemready/systemready-scripts.git
    pushd $TOP_DIR/systemready-scripts/
    if [ -n "$SYS_SCRIPTS_TAG" ]; then
        git checkout $SYS_SCRIPTS_TAG
    fi
    git apply $TOP_DIR/patches/sr-post-script.patch
    echo "SystemReady Scripts" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    URL(sysrdy-scripts) = $(git remote get-url origin)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "    commit(sysrdy-scripts) = $(git rev-parse HEAD)" >> "${SYSTEMREADY_COMMIT_LOG}"
    echo "" >> "${SYSTEMREADY_COMMIT_LOG}"
    popd
}

source /etc/lsb-release

sudo apt install git curl mtools gdisk gcc \
    openssl automake autotools-dev libtool bison flex\
    bc uuid-dev python3 libglib2.0-dev libssl-dev autopoint \
    make g++ build-essential wget gettext dosfstools unzip \
    sbsigntool uuid-runtime monkeysphere gnu-efi \
    libfile-slurp-perl help2man libbsd-dev -y

REL="${DISTRIB_RELEASE//[!0-9]/}"
MAJORREL=${REL:0:2}

if [ $MAJORREL -gt 18 ]; then
    sudo apt install python-is-python3 -y
else
    sudo apt install python -y
fi


init_dir()
{
    mkdir -p $TOP_DIR/output
}

init_dir
get_uefi_src
get_efitools_src
get_sct_src
get_sysarch_acs_src
get_bbr_acs_src
get_buildroot_src
get_cross_compiler
get_edk2-test-parser_src
get_grub_src
get_linux_src
get_linux-acs_src
get_sbmr_acs_src
get_systemready_scripts
