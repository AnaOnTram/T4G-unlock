# `gpu-unlock` for NVIDIA T4G (`10de:1eb4`)

A dedicated fork of [`gpu-unlock`](https://github.com/Zagitta/gpu-unlock) that removes the **1/4-rate Tensor Core cap** on the **NVIDIA T4G (`10de:1eb4`, `TU104GL`)**, unlocking full **Tesla T4 (`10de:1eb8`)** performance (~**4×** across FP16, INT8, and INT4) at boot before the unmodified NVIDIA driver loads.

No VBIOS flash. No patched NVIDIA driver. Volatile per-boot override (resets on full power-off).

---

## Benchmarks (`mmapeak`)

Measured on a **ThinkStation P3 Tiny** with **NVIDIA T4G (`10de:1eb4`, 70 W TDP, Ubuntu 26.04, kernel `7.0.0-48-generic`, driver `580.196.07` GSP-RM)**, compared against a stock **Tesla T4 (`10de:1eb8`)**:

| Benchmark | T4G Locked | T4G Unlocked | Speedup | Stock Tesla T4 |
|---|---:|---:|---:|---:|
| `mma_s4s4s32_8_8_32` (INT4) | `64.0 TOPS` | **`219.3 TOPS`** | **3.43×** | `219.2 TOPS` |
| `mma_s8s8s32_16_16_16` (INT8) | `32.0 TOPS` | **`126.2 TOPS`** | **3.94×** | `127.0 TOPS` |
| `mma_s8s8s32_32_8_16` (INT8) | `32.0 TOPS` | **`125.9 TOPS`** | **3.93×** | `127.0 TOPS` |
| `mma_f16f16f16_16_16_16` (FP16→FP16) | `16.0 TFLOPS` | **`63.8 TFLOPS`** | **3.99×** | `63.8 TFLOPS` |
| `mma_f16f16f16_32_8_16` (FP16→FP16) | `16.0 TFLOPS` | **`63.9 TFLOPS`** | **3.99×** | `63.8 TFLOPS` |
| `mma_f16f16f32_16_16_16` (FP16→FP32) | `16.0 TFLOPS` | **`62.6 TFLOPS`** | **3.91×** | `63.8 TFLOPS` |
| `mma_f16f16f32_32_8_16` (FP16→FP32) | `16.0 TFLOPS` | **`62.5 TFLOPS`** | **3.91×** | `63.9 TFLOPS` |
| `fma_fp32` (scalar FP32) | `6.7 TFLOPS` | `6.6 TFLOPS` | **1.00×** | `6.8 TFLOPS` |
| `fma_fp64` (scalar FP64) | `0.2 TFLOPS` | `0.2 TFLOPS` | **1.00×** | `0.2 TFLOPS` |

- `FEAT_READOUT` (`0x409668`): `0x00824112` → **`0x00000000`**
- `FEAT_SS0` (`0x409664`): `0x00000000` → **`0x88888888`**
- `FEAT_SS1` (`0x40966c`): `0x00000006` → **`0x00000008`**
- `FEAT_PLM` (`0x409650`): `0xffffff8f` → **`0xffffffff`**

---

## Why the T4G Is Capped

The T4G (`1EB4-884-A1`, board `900-2G183-A820-001`) has the **exact same `TU104` rev A1 die and 40-SM floorsweep** as a Tesla T4 (`1EB8-895-A1`), with **six OTP hardware fuses** burned to divide-by-4 (`0x2`):

- `FMLA16`, `FMLA32`, `IMLA0`, `IMLA1`, `IMLA2`, `IMLA4` = **`0x2` (÷4)**
- `DP`, `FFMA`, `IMLA3` = `0x0` (1×)

Because this is a silicon fuse limit (not a VBIOS setting), flashing a Tesla T4 VBIOS cannot remove it. However, `FEATURE_FUSES_OVERRIDE_DISABLE` (`0x0213f0`) is `0x0` and `FEAT_PLM` (`0x409650`) is `0xffffff8f` (L3-writable), so the pre-driver SEC2 Booter payload can open `FEAT_PLM` and write `FEAT_SS0 = 0x88888888`, `FEAT_SS1 = 0x8` to override all nine speed selectors back to full rate.

See [`docs/analysis.md`](docs/analysis.md) for the full BAR0 dump and bit-exact decode, and [`docs/logs.md`](docs/logs.md) for complete raw boot and benchmark logs.

---

## Changes vs. Upstream `Zagitta/gpu-unlock` (`v2.0.0`)

1. **Turing two-write chain ([PR `#294`](https://github.com/Zagitta/gpu-unlock/pull/294), `5247c22`–`326ba8f`)**
   - `kernel/gpu_unlock/falcon.c`: sets `FBIF_CTL |= ALLOW_PHYS_NO_CTX`, clears `DMACTL = 0`, polls `DMACTL & 0x6 == 0` for the TU10x IMEM/DMEM scrub, and tolerates `HALTED` right after reset in `gu_falcon_direct()`.
   - `kernel/gpu_unlock/recipes.c`: uses the Turing two-write chain (`tu102-v67-2w`), writing `FEAT_PLM (0x409650) = 0xffffffff` and `WPR2_ADDR_HI (0x1fa828) = 0x00000000`, releasing ACR mutex 3, and exiting cleanly (`MAILBOX0 = 0`).
   - `kernel/gpu_unlock/unlock_610.c`: tolerates `0xbadf....` on Turing PLM reads before the Booter runs, skips host `restore_frts()`, and skips PCIe FLR (`stage=flr_skipped`) so selectors are preserved.
2. **T4G PCI ID (`kernel/gpu_unlock/recipes.c`)**
   - Added `TU104(0x1eb4)` to `cards[]`.
3. **Skip FLR capability check on Turing (`kernel/gpu_unlock/unlock_610.c`)**
   - The T4G PF reports `PCI_EXP_DEVCAP = 0x012c8de1` (bit 28 = `0`, no PF-level FLR). Vanilla `unlock_transaction_claim()` aborted with `error=-95` (`-EOPNOTSUPP`) even though Turing skips FLR. Checking `PCI_EXP_DEVCAP_FLR` is now skipped when `turing_layout` is true.

---

## Installation (NVIDIA T4G)

### Prerequisites
- Linux host with kernel headers, `dkms`, `python3`, `zstd`, and `build-essential` installed (tested on **Ubuntu 26.04**, kernel **`7.0.0-48-generic`**, NVIDIA driver **`580.196.07`**).
- **Secure Boot disabled** (or MOK enrolled for DKMS signing).
- Local console access recommended for the first cold boot.

### 1. Clone and check your T4G PCI address & baseline registers

```sh
git clone https://github.com/AnaOnTram/gpu-unlock.git
cd gpu-unlock

lspci -D -d 10de:1eb4
# Example: 0000:01:00.0 3D controller: NVIDIA Corporation TU104GL [T4G] (rev a1)

# Optional read-only baseline check:
sudo python3 scripts/check_t4g_regs.py 0000:01:00.0
```

### 2. Install firmware (`610.43.03`) and DKMS module

**Option A — Build & install packages automatically:**
```sh
make install
```

**Option B — Manual DKMS install (recommended for Ubuntu 26.04 or offline firmware reuse):**
```sh
# Fetch and install firmware (or install an existing gpu-unlock-firmware_2.0.0_all.deb via dpkg -i):
make assets
sudo make install-firmware

# Install, build, and activate the patched DKMS module:
sudo rm -rf /usr/src/gpu-unlock-2.0.0
sudo make install-dkms
sudo dkms remove -m gpu-unlock -v 2.0.0 --all 2>/dev/null || true
sudo dkms add -m gpu-unlock -v 2.0.0
sudo dkms build -m gpu-unlock -v 2.0.0 -k "$(uname -r)"
sudo dkms install -m gpu-unlock -v 2.0.0 -k "$(uname -r)"
```

### 3. Add `gpu_unlock` to the initramfs

- **Ubuntu 26.04 / Fedora / `dracut`:**
  ```sh
  sudo make install-dracut
  sudo cp -p "/boot/initrd.img-$(uname -r)" "/boot/initrd.img-$(uname -r).pre-gpu-unlock.bak"
  sudo dracut --force "/boot/initrd.img-$(uname -r)" "$(uname -r)"
  lsinitrd "/boot/initrd.img-$(uname -r)" | grep -E "gpu_unlock|gpu-unlock"
  ```
- **Ubuntu 24.04 / Debian / `initramfs-tools`:**
  ```sh
  sudo make install-initramfs-tools
  sudo update-initramfs -u -k "$(uname -r)"
  ```

### 4. Configure GRUB kernel parameters

Replace `0000:01:00.0` with your T4G's PCI address from Step 1. Keep `gpu_unlock.dyndbg=+p` on the first boot if you want full stage-by-stage logs (optional afterwards).

```sh
sudo cp -p /etc/default/grub /etc/default/grub.pre-gpu-unlock.bak
sudo sed -i -E 's/^GRUB_TIMEOUT_STYLE=.*/GRUB_TIMEOUT_STYLE=menu/' /etc/default/grub
sudo sed -i -E 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=5/' /etc/default/grub
sudo sed -i -E 's|^GRUB_CMDLINE_LINUX_DEFAULT=.*|GRUB_CMDLINE_LINUX_DEFAULT="quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p"|' /etc/default/grub
sudo update-grub
```

### 5. Cold power-off and power-on

Run a **full shutdown** (`sudo shutdown -h now`) and cold power-on — **not** a warm `reboot`. `gpu_unlock` refuses to run if `WPR2_ADDR_HI != 0` (`-EBUSY`).

### 6. Verify

```sh
# 1. Confirm clean handoff before nvidia.ko loaded:
sudo journalctl -k -b | grep -E 'gpu_unlock|NVRM'

# 2. Confirm FEAT_READOUT == 0x00000000 (UNLOCKED):
sudo python3 scripts/check_t4g_regs.py 0000:01:00.0

# 3. Confirm ~4x Tensor Core throughput with mmapeak:
~/mmapeak/build/mmapeak -t 2.0
```

Expected boot log ending:
```text
pci 0000:01:00.0: gpu_unlock: stage=flr_skipped (Turing clean handoff) ss0=0x88888888 ss1=0x8 readout=0x0
pci 0000:01:00.0: gpu_unlock: stage=handoff ret=0 state=4 retained=0 pages=0/7179 cleanup=0
pci 0000:01:00.0: gpu_unlock: unlocked
```

### Rollback / Disabling
- **One-off boot bypass:** press `e` at the 5-second GRUB menu and remove `gpu_unlock.targets=...` from the `linux` line.
- **Permanent disable:** remove `gpu_unlock.targets=...` from `/etc/default/grub` and run `sudo update-grub`, or restore `/etc/default/grub.pre-gpu-unlock.bak` and `/boot/initrd.img-$(uname -r).pre-gpu-unlock.bak`.

### Note on Suspend / Resume
Suspend to RAM powers off the GPU and clears the speed overrides. By default (`gpu_unlock.resume=1`), the module registers a suspend notifier to re-unlock on resume. Pass `gpu_unlock.resume=0` to disable this behavior.

---

## Repository Structure

```text
.
├── docs/
│   ├── analysis.md             # Hardware root cause, BAR0 OTP fuse proof & patch notes
│   └── logs.md                 # Complete locked, Tesla T4 ref, -95 error & unlocked logs
├── scripts/
│   └── check_t4g_regs.py       # Read-only BAR0 fuse & FEAT_READOUT diagnostic tool
├── kernel/gpu_unlock/          # Linux kernel module (DKMS) with T4G + PR #294 patches
├── firmware/                   # Pinned 610.43.03 firmware fetch & extraction scripts
├── packaging/
│   ├── boot/                   # dracut, initramfs-tools, and mkinitcpio configs
│   ├── arch/                   # Arch PKGBUILD
│   ├── rpm/                    # Fedora/RHEL RPM spec
│   └── snapshot.sh             # Source snapshot helper for packaging
├── debian/                     # Debian/Ubuntu DKMS & firmware packaging
├── licenses/                   # GPL-2.0, NVIDIA-MIT, and CMP40HX-MIT notices
├── tests/                      # Packaging & container build smoke tests
├── Makefile
└── VERSION
```

---

## Credits & Licensing

- Upstream project: [`Zagitta/gpu-unlock`](https://github.com/Zagitta/gpu-unlock) (`v2.0.0`, GPL-2.0-only).
- Turing two-write chain & scrub-poll fixes: [`Zagitta/gpu-unlock#294`](https://github.com/Zagitta/gpu-unlock/pull/294) and `nlzy/turing-unlock`.
- Kernel module and build/packaging scripts are **GPL-2.0-only** (`licenses/GPL-2.0.txt`). Extracted NVIDIA firmware remains under NVIDIA's own terms (see [`firmware/NOTICE.md`](firmware/NOTICE.md)).
