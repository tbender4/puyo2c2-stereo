#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="${REPO_DIR:-/repo}"
BUILD_ROOT="${BUILD_ROOT:-/build/BizHawk}"
PATCH_FILE="${REPO_DIR}/emu/bizhawk-libmame-segac2-stereo.patch"
OUT_DIR="${REPO_DIR}/workspace/build"
JOBS="${JOBS:-$(nproc)}"
FULL="${FULL:-0}"
BIZHAWK_REF="${BIZHAWK_REF:-2.11.1}"

mkdir -p "${OUT_DIR}"

if [ ! -d "${BUILD_ROOT}/.git" ]; then
    echo "=== Cloning TASEmulators/BizHawk (${BIZHAWK_REF}, shallow) ==="
    git clone --depth 1 --branch "${BIZHAWK_REF}" https://github.com/TASEmulators/BizHawk.git "${BUILD_ROOT}"
fi

cd "${BUILD_ROOT}"
if [ "$(git rev-parse HEAD)" != "$(git rev-parse --verify "${BIZHAWK_REF}^{commit}")" ]; then
    echo "Build cache does not match ${BIZHAWK_REF}. Use a fresh build volume." >&2
    exit 1
fi

# Initialize only the submodules needed for waterbox + mame-arcade
if [ ! -e "${BUILD_ROOT}/waterbox/musl/.git" ] || [ ! -e "${BUILD_ROOT}/waterbox/mame-arcade/mame/.git" ]; then
    echo "=== Initializing Waterbox & MAME submodules ==="
    git submodule update --init --depth 1 waterbox/musl waterbox/mame-arcade/mame
fi

# Only the patched driver belongs to this build.
cd "${BUILD_ROOT}/waterbox/mame-arcade/mame"
git restore --source=HEAD -- src/mame/sega/segac2.cpp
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
    (
        cd libcxx
        # BizHawk 2.11.1 omits compiler-rt's CMake modules from the sparse checkout.
        ./setup-llvm.sh
        git -C ../llvm-project sparse-checkout add llvm/cmake
        CMAKE_BUILD_PARALLEL_LEVEL="${JOBS}" ./do-everything.sh
    )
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
    mv -f mame-arcade/mame/libsegac2.wbx "${OBJ_DIR}/libmamearcade.wbx"
    strip --strip-all -wK "mame_*" -K "co_clean" -K "ecl_seal" -K "__wbxsysinfo" "${OBJ_DIR}/libmamearcade.wbx"
fi

cp -f "${OBJ_DIR}/libmamearcade.wbx" "${OUT_DIR}/libmamearcade.wbx"
zstd -19 -f "${OUT_DIR}/libmamearcade.wbx" -o "${OUT_DIR}/libmamearcade.wbx.zst"
ls -lh "${OUT_DIR}/libmamearcade.wbx" "${OUT_DIR}/libmamearcade.wbx.zst"
echo "=== DONE: ${OUT_DIR}/libmamearcade.wbx.zst ==="
