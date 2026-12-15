#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="${REPO_DIR:-/repo}"
BUILD_ROOT="${BUILD_ROOT:-/build/BizHawk}"
PATCH_FILE="${REPO_DIR}/emu/bizhawk-libmame-segac2-stereo.patch"
OUT_DIR="${REPO_DIR}/workspace/build"
JOBS="${JOBS:-$(nproc)}"
FULL="${FULL:-0}"

mkdir -p "${OUT_DIR}"

if [ ! -d "${BUILD_ROOT}/.git" ]; then
    echo "=== Cloning TASEmulators/BizHawk (${BIZHAWK_REF:-2.11.1}, shallow) ==="
    git clone --depth 1 --branch "${BIZHAWK_REF:-2.11.1}" https://github.com/TASEmulators/BizHawk.git "${BUILD_ROOT}"
fi

cd "${BUILD_ROOT}"

# Initialize only the submodules needed for waterbox + mame-arcade
if [ ! -e "${BUILD_ROOT}/waterbox/musl/.git" ] || [ ! -e "${BUILD_ROOT}/waterbox/mame-arcade/mame/.git" ]; then
    echo "=== Initializing Waterbox & MAME submodules ==="
    git submodule update --init --depth 1 waterbox/musl waterbox/mame-arcade/mame
fi

# Always reset MAME submodule cleanly and apply our stereo patch
cd "${BUILD_ROOT}/waterbox/mame-arcade/mame"
git checkout -- .
git apply "${PATCH_FILE}"
echo "=== Applied bizhawk-libmame-segac2-stereo.patch cleanly ==="

# Build Waterbox sysroot (musl + emulibc + libco + libcxx) once (cached in /build/BizHawk)
cd "${BUILD_ROOT}/waterbox"
if [ ! -x "${BUILD_ROOT}/waterbox/sysroot/bin/musl-clang" ]; then
    echo "=== Building Waterbox musl sysroot (one-time) ==="
    (cd musl && ./wbox_configure.sh && ./wbox_build.sh)
fi

echo "=== Building emulibc & libco (-j${JOBS}) ==="
make -C emulibc -j"${JOBS}"
make -C libco -j"${JOBS}"

if [ ! -f "${BUILD_ROOT}/waterbox/sysroot/lib/libc++.a" ]; then
    echo "=== Building Waterbox libcxx (one-time) ==="
    (cd libcxx && CMAKE_BUILD_PARALLEL_LEVEL="${JOBS}" ./do-everything.sh)
fi

# Build libmamearcade.wbx
OBJ_DIR="${BUILD_ROOT}/waterbox/mame-arcade/obj/release"
mkdir -p "${OBJ_DIR}"
rm -f "${OBJ_DIR}/libmamearcade.wbx"

if [ "${FULL}" = "1" ]; then
    echo "=== Building FULL libmamearcade.wbx (-j${JOBS}) ==="
    make -C mame-arcade -j"${JOBS}"
else
    echo "=== Building FAST single-driver (segac2) libmamearcade.wbx (-j${JOBS}) ==="
    make SUBTARGET=segac2 SOURCES=src/mame/sega/segac2.cpp WATERBOX=1 OPTIMIZE=s DEPRECATED=0 NOWERROR=1 \
        WBX_DIR="${BUILD_ROOT}/waterbox" BUILDDIR="${OBJ_DIR}" -C "${BUILD_ROOT}/waterbox/mame-arcade/mame" -j"${JOBS}"
    WBX_SRC=$(ls -1 "${BUILD_ROOT}/waterbox/mame-arcade/mame/"*.wbx | head -n 1)
    mv -f "${WBX_SRC}" "${OBJ_DIR}/libmamearcade.wbx"
    strip --strip-all -wK "mame_*" -K "co_clean" -K "ecl_seal" -K "__wbxsysinfo" "${OBJ_DIR}/libmamearcade.wbx"
fi

cp -f "${OBJ_DIR}/libmamearcade.wbx" "${OUT_DIR}/libmamearcade.wbx"
zstd -19 -f "${OUT_DIR}/libmamearcade.wbx" -o "${OUT_DIR}/libmamearcade.wbx.zst"
ls -lh "${OUT_DIR}/libmamearcade.wbx" "${OUT_DIR}/libmamearcade.wbx.zst"
echo "=== DONE: ${OUT_DIR}/libmamearcade.wbx.zst ==="
