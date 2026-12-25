#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Rebuild both launchers using the verified SDK source, reusing the original
# FSR4 in-game module (the training inputs are not included upstream).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [ "$#" -ne 3 ]; then
    echo "Usage: bash toolchain/fw1423/rebuild.sh upstream.elf sdk-source-dir output-dir" >&2
    exit 2
fi
SRC="$(realpath "$1")"
SDK_SRC="$(realpath "$2")"
mkdir -p "$3"
OUT="$(realpath "$3")"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
PIN=dfcd88c5b30c6afd60a8ee771e46fef23e6a6aa0
if [ -d "$SDK_SRC/.git" ] && [ "$(git -C "$SDK_SRC" rev-parse HEAD)" != "$PIN" ]; then
    echo "SDK checkout is not the pinned commit $PIN" >&2; exit 1
fi
# Both versions must reach the same case body. Do not weaken firmware checks.
python3 - "$SDK_SRC/crt/kernel.c" <<'PY'
import re, sys
from pathlib import Path
s = Path(sys.argv[1]).read_text()
pattern = r'case\s+0x14220000\s*:\s*case\s+0x14230000\s*:'
if not re.search(pattern, s, flags=re.I):
    raise SystemExit("SDK does not contain the expected shared 14.22/14.23 case")
PY
python3 "$ROOT/toolchain/fw1423/compat.py" extract "$SRC" "$TMP/upstream-worker.elf"
export LLVM_CONFIG="${LLVM_CONFIG:-llvm-config-18}"
export LLVM_BIN="$("$LLVM_CONFIG" --bindir)"
export PATH="$LLVM_BIN:$PATH"
export PS5_PAYLOAD_SDK="$TMP/sdk"
make -C "$SDK_SRC" -j2 install DESTDIR="$PS5_PAYLOAD_SDK" LLVM_CONFIG="$LLVM_CONFIG"
# No C++ runtime build is required for the C-only worker and auto-launcher.
cd "$ROOT"
MODULE_FROM="$TMP/upstream-worker.elf" VARIANT=120 NODLL=1 TESTER=0 DIAG=0 \
    bash native/one/build.sh
PAYLOAD="$ROOT/native/one/ps5-fg.elf" OUT=ps5-vicefx-1.1.3-test1-fw14.23-rebuilt.elf \
    bash native/auto/build.sh
AUTO="$ROOT/native/auto/ps5-vicefx-1.1.3-test1-fw14.23-rebuilt.elf"
python3 "$ROOT/toolchain/fw1423/compat.py" verify "$SRC" "$ROOT/native/one/ps5-fg.elf" "$AUTO"
cp "$AUTO" "$OUT/"
(cd "$OUT" && sha256sum ps5-vicefx-1.1.3-test1-fw14.23-rebuilt.elf > SHA256SUMS.txt)
