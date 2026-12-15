#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

import struct
import zlib

from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

namespace_imports = [
    'hardware/oplus',
    'hardware/qcom-caf/sm8650',
    'vendor/oneplus/sm8650-common',
    'vendor/qcom/opensource/commonsys-intf/display',
]

def lib_fixup_vendor_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'vendor' else None

def imx906_fullres_fixup(ctx, file, file_path, *args, **kwargs):
    # OP12-style true-50MP (8192x6144) enable for IMX906, mirroring the
    # sm8650-common "full res" commit b76c304 on sunny_lyt808.bin.
    #
    # The v5.0.2 Chromatix container dedups 4-byte record values through one
    # canonical node each. Record #472 (id 0x1da, f3 group 0xf7, 73 members)
    # is the unique structural analogue of OP12's lyt808 rec#411: per-mode
    # block [val=1][group member val=4][8B {0, 2.0f} record]. Stock shares
    # the val=4 node (data rel 0x5bd7) with all 72 siblings; the fixup
    # repoints ONLY this record's dataOff to the private zero node at
    # data rel 0x5bf5 (+0x1e, the same geometric delta OP12 used:
    # 0x5267 -> 0x5285), so it reads 0 without touching the other 72.
    #
    # Table entry: 16 B at file offset 0x2000 = {dataOff, size, f3, id}.
    # data_base (last type-1 section) = 0x40244. Only that entry's low
    # dataOff byte (0xd7 -> 0xf5) and the trailing CRC32 (LE over all
    # preceding bytes) change. Fail-closed: refuses anything that is not the
    # exact stock pre-state; no-op if already patched.
    # See device/oneplus/giuliac/FULLRES_NOTES.md for the full analysis.
    with open(file_path, 'rb') as f:
        data = bytearray(f.read())

    if len(data) != 477039 or not data.startswith(b'QTI Chromatix Header'):
        raise ValueError(
            f'{file_path}: not the expected stock IMX906 v5 blob '
            f'(size {len(data)}, magic {bytes(data[:20])!r})'
        )

    crc_stored = struct.unpack('<I', data[-4:])[0]
    crc_calc = zlib.crc32(bytes(data[:-4])) & 0xFFFFFFFF
    if crc_stored != crc_calc:
        raise ValueError(
            f'{file_path}: stock CRC mismatch (stored {crc_stored:08x}, '
            f'calc {crc_calc:08x})'
        )

    entry_off = 0x2000
    data_base = 0x40244
    entry = struct.unpack('<IIII', data[entry_off:entry_off + 16])

    if entry == (0x5bf5, 4, 0xF7, 0x1DA):
        return  # already patched

    if entry != (0x5BD7, 4, 0xF7, 0x1DA):
        raise ValueError(
            f'{file_path}: unexpected table entry at {entry_off:#x}: '
            f'{tuple(hex(x) for x in entry)}'
        )

    target = struct.unpack('<I', data[data_base + 0x5BF5:data_base + 0x5BF9])[0]
    if target != 0:
        raise ValueError(
            f'{file_path}: repoint target node is not zero (u32={target})'
        )

    data[entry_off] = 0xF5
    data[-4:] = struct.pack('<I', zlib.crc32(bytes(data[:-4])) & 0xFFFFFFFF)

    with open(file_path, 'wb') as f:
        f.write(data)

lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    (
        'libarcsoft_triple_sat',
        'libarcsoft_triple_zoomtranslator',
        'libdualcam_optical_zoom_control',
        'libdualcam_video_optical_zoom',
        'libhwconfigurationutil',
        'libPanelChaplin',
        'libpwirisfeature',
        'libpwirishalwrapper',
        'libtriplecam_optical_zoom_control',
        'libtriplecam_video_optical_zoom',
        'vendor.oplus.hardware.displaycolorfeature-V1-ndk',
        'vendor.pixelworks.hardware.display@1.0',
        'vendor.pixelworks.hardware.display@1.1',
        'vendor.pixelworks.hardware.display@1.2',
        'vendor.pixelworks.hardware.feature@1.0',
        'vendor.pixelworks.hardware.feature@1.1',
    ): lib_fixup_vendor_suffix,
}

blob_fixups: blob_fixups_user_type = {
    'odm/lib64/libAlgoProcess.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V3-ndk.so', 'android.hardware.graphics.common-V7-ndk.so')
        .replace_needed('android.hardware.graphics.common-V4-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    (
        'vendor/lib64/libpwirishalwrapper.so',
        'odm/lib64/libpwirishalwrapper.so',
    ): blob_fixup()
        .replace_needed(
            'android.hardware.graphics.composer3-V2-ndk.so',
            'android.hardware.graphics.composer3-V3-ndk.so',
        ),
    (
        'odm/lib64/libEIS.so',
        'odm/lib64/libEISLive.so',
        'odm/lib64/libHIS.so',
        'odm/lib64/libOGLManager.so',
        'odm/lib64/libOPAlgoCamAiBeautyFaceRetouchCn.so',
        'odm/lib64/libOPAlgoCamFaceBeautyCap.so',
    ): blob_fixup()
        .clear_symbol_version('AHardwareBuffer_acquire')
        .clear_symbol_version('AHardwareBuffer_allocate')
        .clear_symbol_version('AHardwareBuffer_describe')
        .clear_symbol_version('AHardwareBuffer_lock')
        .clear_symbol_version('AHardwareBuffer_lockPlanes')
        .clear_symbol_version('AHardwareBuffer_release')
        .clear_symbol_version('AHardwareBuffer_unlock')
        .replace_needed('libui.so', 'libui-stock.so'),
    'odm/lib64/libarcsoft_high_dynamic_range_v4.so': blob_fixup()
        .clear_symbol_version('remote_handle_close')
        .clear_symbol_version('remote_handle_invoke')
        .clear_symbol_version('remote_handle_open')
        .clear_symbol_version('remote_register_buf_attr')
        .clear_symbol_version('remote_register_buf'),
    (
        'odm/lib64/libCOppLceTonemapAPI.so',
        'odm/lib64/libSuperRaw.so',
        'odm/lib64/libYTCommon.so',
        'odm/lib64/libyuv2.so',
    ): blob_fixup()
        .replace_needed('libstdc++.so', 'libstdc++_vendor.so'),
    (
        'vendor/lib64/libcwb_qcom_aidl.so',
    ): blob_fixup()
        .add_needed('libui_shim.so'),
    (
        'vendor/lib64/libdpps.so',
        'vendor/lib64/libsnapdragoncolor-manager.so',
        'odm/lib64/libdisplaycolorfeature.so',
        'odm/lib64/libdisplayfossfeature_nature.so',
    ): blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2_stock.so'),
    'vendor/etc/libnfc-nci.conf': blob_fixup()
        .regex_replace('NFC_DEBUG_ENABLED=1', 'NFC_DEBUG_ENABLED=0'),
    'vendor/etc/libnfc-nxp.conf': blob_fixup()
        .regex_replace(r'(NXPLOG_\w+_LOGLEVEL[^\n]*?)0x03', r'\g<1>0x02')
        .regex_replace('NFC_DEBUG_ENABLED=1', 'NFC_DEBUG_ENABLED=0'),
    'odm/lib64/libImageWarpMask.so': blob_fixup()
        .fix_soname(),
    (
        'odm/lib64/camera/components/com.oplus.node.mvgsat.so',
        'odm/lib64/camera/components/com.oplus.node.sstabphoto.so',
        'odm/lib64/hw/camera.oemlayer.so',
        'odm/lib64/libmvgcommon.so',
        'odm/lib64/libsharebuffer_impl.so',
        'vendor/lib64/camera/components/com.qti.node.dewarp.so',
    ): blob_fixup()
        .replace_needed('libui.so', 'libui-stock.so'),
    # true 50MP (8192x6144) sensor-blob repoint; see imx906_fullres_fixup()
    'odm/lib64/camera/com.qti.sensormodule.sunny_imx906.bin': blob_fixup()
        .call(imx906_fullres_fixup),
    'vendor/lib64/libui-stock.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V4-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),

    'odm/bin/hw/vendor.oplus.hardware.biometrics.face@1.0-service_uff': blob_fixup()
        .add_needed('libbase_shim.so'),

    'odm/etc/init/vendor.oplus.hardware.biometrics.face@1.0-service.rc': blob_fixup()
        .regex_replace(r'(group system input\n)', r'\1    task_profiles ProcessCapacityHigh MaxPerformance\n'),

    'vendor/lib64/libcamera2ndk_vendor.so': blob_fixup()
        .replace_needed('android.frameworks.cameraservice.device-V1-ndk.so', 'android.frameworks.cameraservice.device-V3-ndk.so')
        .replace_needed('android.frameworks.cameraservice.service-V1-ndk.so', 'android.frameworks.cameraservice.service-V3-ndk.so'),

    'vendor/etc/audio/sku_pineapple/audio_policy_configuration.xml': blob_fixup()
        .regex_replace(r'(?m)^.*Bluetooth Audio HAL for hearing aid.*\n', '')
        .regex_replace(r'(?m)^.*bluetooth_qti_hearing_aid_audio_policy_configuration\.xml.*\n', ''),

}  # fmt: skip

module = ExtractUtilsModule(
    'giuliac',
    'oneplus',
    namespace_imports=namespace_imports,
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    add_firmware_proprietary_file=True,
)

if __name__ == '__main__':
    utils = ExtractUtils.device_with_common(module, 'sm8650-common', module.vendor)
    utils.run()
