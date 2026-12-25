# Firmware 14.23 compatibility (experimental)

This overlay is based on windystrife/ps5-vicefx commit
`2e7394dc9fe2834bf8cfbae1bb8f3dfef949ed46` and the upstream
[v1.1.3-test1](https://github.com/windystrife/ps5-vicefx/releases/tag/v1.1.3-test1)
source change. The three changed game source/test files are the exact contents
produced by applying the upstream `fix-33.diff`. Its original copy is retained in
`vendor/fix-33.diff` for audit.

## What was fixed

The resident auto-launcher and the embedded worker in the upstream release both
contain an SDK startup firmware comparison for 14.22 (`0x14220000`) but no
case for 14.23 (`0x14230000`). When initialization fails, the game is not
reached. The inspected SDK source has the same kernel-offset case body for
14.22 and 14.23, without replacing or weakening the earlier firmware cases.

Two independent build targets are intentionally provided:

| Artifact | Method | Firmware scope |
| --- | --- | --- |
| `vicefx-fw14.23-hotfix` | Exact two-byte compatibility patch on the known upstream ELF, SHA-256 verified | 14.23 only; the original 14.22 comparison is replaced |
| `vicefx-fw14.23-rebuilt-experimental` | Compile the worker and auto-launcher from source with the updated SDK; retain the upstream game module | SDK recognizes 14.22 and 14.23; actual console compatibility remains unverified |

The exact hotfix is a reproducible reproduction of the diagnostic build, not
a source rebuild. The rebuilt artifact has a distinct filename and its own
SHA-256; it must be tested before promotion. Other game-code guards, the
project's firmware profiles and the graphics module are not changed by the
14.23 SDK adaptation. Rebuilding with the new SDK does not imply that every
game feature supports every firmware.

## Build in GitHub Actions

1. Enable Actions in the fork if prompted.
2. Open **ViceFX FW 14.23 compatibility**, then **Run workflow**.
3. Inspect both jobs. Download their separately named artifacts from the run.
4. Test the rebuilt artifact on the console before publishing; use a clean
   jailbreak session and do not run ViceTuner/another frame-gen mod
   simultaneously.
5. A first release may use the exact hotfix filename
   `ps5-vicefx-1.1.3-test1-fw14.23.elf`, as a pre-release. Do not reuse that
   filename or its checksum for the source-rebuilt artifact.

The existing upstream Payload Manager feed (`repo.json`) is left unchanged.
A separate fork feed should only be activated after the matching release asset
is published.

## Local build (Linux / WSL)

The supplied SDK source archive is kept intact, including its own LICENSE.
It is the snapshot identified by archive comment
`dfcd88c5b30c6afd60a8ee771e46fef23e6a6aa0`, from the
[PS5 Payload SDK](https://github.com/ps5-payload-dev/sdk) project. Its SHA-256
is checked by CI before extraction. This dedicated build uses the pinned
SDK rather than altering the upstream module SDK or `toolchain/setup.sh`.

```bash
sudo apt-get install -y clang-18 llvm-18 llvm-18-dev lld-18 make gcc g++ binutils unzip zlib1g-dev
curl -fL https://github.com/windystrife/ps5-vicefx/releases/download/v1.1.3-test1/ps5-vicefx-1.1.3-test1.elf -o /tmp/vicefx-upstream.elf
echo '8689121f887d525f7e151662a87f0a1890fc05206630da3d6153eddfcaa8953d  toolchain/fw1423/vendor/sdk-dfcd88c.zip' | sha256sum -c -
unzip -q toolchain/fw1423/vendor/sdk-dfcd88c.zip -d /tmp/vicefx-sdk
bash toolchain/fw1423/rebuild.sh /tmp/vicefx-upstream.elf /tmp/vicefx-sdk/sdk-master dist/rebuilt
```

To reproduce the exact two-byte hotfix without an SDK:

```bash
python3 toolchain/fw1423/compat.py hotfix /tmp/vicefx-upstream.elf ps5-vicefx-1.1.3-test1-fw14.23.elf
```

**Build limitation:** the upstream FSR4 module build requires external
trained model inputs not included in the source archive (see BUILD.md and
`toolchain/fsr4/build-f1-wsl.sh`). The rebuild therefore extracts the
original in-game module from the hash-pinned upstream ELF and uses the
upstream `MODULE_FROM` feature. The helper verifies that the module remains
byte-identical in the rebuilt worker and the worker remains byte-identical
inside the rebuilt auto-launcher. This is a loader rebuild, not a complete
rebuild of FSR4. The original project licenses and attribution are retained.
Do not include a Lossless.dll, any game file, or private material in releases.

## Credits

ViceFX by windystrife; ps5-mvfg by Swordpdf; PS5 Payload SDK by the
ps5-payload-dev contributors. The original `LICENSE` and source headers
remain unchanged.
