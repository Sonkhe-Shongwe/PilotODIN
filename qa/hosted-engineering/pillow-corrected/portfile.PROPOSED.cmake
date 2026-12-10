vcpkg_from_github(
    OUT_SOURCE_PATH SOURCE_PATH
    REPO uclouvain/openjpeg
    REF "v${VERSION}"
    SHA512 702a10e20caaf8209684ded7c9fcf32f5ba6a972cf2d9fcf2611cdc6a446d2c3bb60324205758e6b6f92278c8cf4ef0fbae511e6ffb45ed6e8df514db0c6ab25
    HEAD_REF master
    PATCHES
        pkgconfig.diff
        third-party.diff
        pilotodin-osv-2025-219.diff
)

# Verify the exact corrected raw bytes before configuring or compiling.
set(PILOTODIN_J2K_PATH "${SOURCE_PATH}/src/lib/openjp2/j2k.c")
if(NOT EXISTS "${PILOTODIN_J2K_PATH}" OR IS_DIRECTORY "${PILOTODIN_J2K_PATH}" OR IS_SYMLINK "${PILOTODIN_J2K_PATH}")
    message(FATAL_ERROR "PILOTODIN_OPENJPEG_PATCH_SOURCE_UNAVAILABLE")
endif()
file(SIZE "${PILOTODIN_J2K_PATH}" PILOTODIN_J2K_SIZE)
if(NOT PILOTODIN_J2K_SIZE EQUAL 514780)
    message(FATAL_ERROR "PILOTODIN_OPENJPEG_PATCH_SIZE expected=514780 observed=${PILOTODIN_J2K_SIZE}")
endif()
file(SHA256 "${PILOTODIN_J2K_PATH}" PILOTODIN_J2K_SHA256)
if(NOT PILOTODIN_J2K_SHA256 STREQUAL "3d620476b17cb0a16ef8fab769ed4024eed3212109ad06a2aef8134d279a4e49")
    message(FATAL_ERROR "PILOTODIN_OPENJPEG_PATCH_IDENTITY expected=3d620476b17cb0a16ef8fab769ed4024eed3212109ad06a2aef8134d279a4e49 observed=${PILOTODIN_J2K_SHA256}")
endif()
message(STATUS "PILOTODIN_OPENJPEG_PATCH_VERIFIED ad76aca7da90dc9ddd8e106918d15ad4d6b57210 sha256=${PILOTODIN_J2K_SHA256}")
string(COMPARE EQUAL "${VCPKG_LIBRARY_LINKAGE}" "static" BUILD_STATIC_LIBS)

vcpkg_check_features(OUT_FEATURE_OPTIONS FEATURE_OPTIONS
    FEATURES
        "jpip"          BUILD_JPIP
        "tools"         BUILD_CODEC
        "tools"         BUILD_LUTS_GENERATOR
)

if(NOT VCPKG_TARGET_IS_WINDOWS AND "tools" IN_LIST FEATURES)
    list(APPEND FEATURE_OPTIONS 
        -DBUILD_JPIP_SERVER=ON
        "-DFCGI_INCLUDE_DIR=${CURRENT_INSTALLED_DIR}/include/fastcgi"
    )
endif()

vcpkg_cmake_configure(
    SOURCE_PATH "${SOURCE_PATH}"
    OPTIONS
        -DBUILD_DOC:BOOL=OFF
        -DBUILD_STATIC_LIBS=${BUILD_STATIC_LIBS}
        -DCMAKE_DISABLE_FIND_PACKAGE_Java=ON
        -DOPENJPEG_INSTALL_SUBDIR=.
        -DOPENJPEG_INSTALL_PACKAGE_DIR=share/openjpeg
        ${FEATURE_OPTIONS}
    MAYBE_UNUSED_VARIABLES
        CMAKE_DISABLE_FIND_PACKAGE_Java
)

vcpkg_cmake_install()
vcpkg_copy_pdbs()
vcpkg_cmake_config_fixup()
vcpkg_fixup_pkgconfig()

set(TOOL_NAMES "")
if("tools" IN_LIST FEATURES)
    list(APPEND TOOL_NAMES opj_compress opj_decompress opj_dump opj_dec_server opj_jpip_addxml opj_jpip_test opj_jpip_transcode)
endif()
if(TOOL_NAMES)
    vcpkg_copy_tools(TOOL_NAMES ${TOOL_NAMES} AUTO_CLEAN)
endif()

if(VCPKG_TARGET_IS_WINDOWS AND NOT VCPKG_TARGET_IS_MINGW)
    file(WRITE "${CURRENT_PACKAGES_DIR}/include/openjpeg\.h" [[
/* vcpkg VS legacy compatibility */
#include "openjpeg-2.5/openjpeg.h"
]])
    file(WRITE "${CURRENT_PACKAGES_DIR}/include/opj_config\.h" [[
/* vcpkg VS legacy compatibility */
#include "openjpeg-2.5/opj_config.h"
]])
endif()

file(READ "${CURRENT_PACKAGES_DIR}/include/openjpeg-2.5/openjpeg\.h" OPENJPEG_H)
if(VCPKG_LIBRARY_LINKAGE STREQUAL "static")
    string(REPLACE "defined(OPJ_STATIC)" "1" OPENJPEG_H "${OPENJPEG_H}")
else()
    string(REPLACE "defined(OPJ_STATIC)" "0" OPENJPEG_H "${OPENJPEG_H}")
endif()
string(REPLACE "defined(DLL_EXPORT)" "0" OPENJPEG_H "${OPENJPEG_H}")
file(WRITE "${CURRENT_PACKAGES_DIR}/include/openjpeg-2.5/openjpeg\.h" "${OPENJPEG_H}")

file(REMOVE_RECURSE "${CURRENT_PACKAGES_DIR}/debug/include")

file(INSTALL "${CURRENT_PORT_DIR}/usage" DESTINATION "${CURRENT_PACKAGES_DIR}/share/${PORT}")
vcpkg_install_copyright(FILE_LIST "${SOURCE_PATH}/LICENSE")
