# NVIDIA T4G (`10de:1eb4`) Tensor Core Unlock

This document records the hardware root-cause analysis, exact BAR0 fuse/register dumps, kernel modifications, full boot logs, and before/after `mmapeak` benchmarks for unlocking full **4× Tensor Core throughput** on the **NVIDIA T4G** (`10de:1eb4`, `TU104GL`).

---

## 1. Summary

Out of the box, the NVIDIA T4G (`10de:1eb4`, `1EB4-884-A1`, board `900-2G183-A820-001`) uses the **exact same `TU104` rev A1 silicon and 40-SM floorsweep** as a standard datacenter **Tesla T4** (`10de:1eb8`, `1EB8-895-A1`, board `900-2G183-0000-000`), but runs every Tensor Core precision (`FP16→FP16`, `FP16→FP32`, `INT8`, `INT4`) at **1/4 rate** (~16 TFLOPS FP16 vs. ~64 TFLOPS on Tesla T4).

Read-only BAR0 inspection proves:
1. **The constraint is a factory OTP hardware fuse, not a VBIOS setting**: six `OPT_SM_SPEED_SELECT` fuses (`FMLA16`, `FMLA32`, `IMLA0`, `IMLA1`, `IMLA2`, `IMLA4`) are blown to `0x2` (divide-by-4), while `DP` and `FFMA` remain `0x0` (full rate). No VBIOS/software override bit is set in `SS0`/`SS1`.
2. **The physical Tensor Core silicon is intact and overrideable**: `FEATURE_FUSES_OVERRIDE_DISABLE` (`0x0213f0`) is `0x0`, and `FEAT_PLM` (`0x409650`) is `0xffffff8f` (L3-writable, matching GeForce Turing cards).
3. **Unlocking restores full Tesla T4 performance (~4× gain)**: with the Turing two-write chain (upstream PR `#294`), `TU104(0x1eb4)` added to `recipes.c`, and the Turing FLR claim check fixed in `unlock_610.c`, the T4G reaches **63.9 TFLOPS FP16**, **126.2 TOPS INT8**, and **219.3 TOPS INT4** under unmodified NVIDIA driver `580.196.07` (GSP-RM) within its stock 70 W TDP.

---

## 2. What Was Constraining the T4G Before

### 2.1 Hardware comparison: NVIDIA T4G vs. stock Tesla T4

| Property | NVIDIA T4G (`ThinkStation-P3-Tiny`) | Stock Tesla T4 (reference) |
|---|---|---|
| PCI Device / Subsystem ID | `0x1EB410DE` / `0x157D10DE` | `0x1EB810DE` / `0x12A210DE` |
| Board / GPU Part Number | `900-2G183-A820-001` / `1EB4-884-A1` | `900-2G183-0000-000` / `1EB8-895-A1` |
| VBIOS | `90.04.AF.00.02` | `90.04.96.00.01` |
| `PMC_BOOT_0` (`0x000000`) | `0x164000a1` (`TU104` A1) | `0x164000a1` (`TU104` A1) |
| `STATUS_OPT_GPC` (`0x021c1c`) | `0x00000001` (5 active GPCs) | `0x00000001` (5 active GPCs) |
| `STATUS_OPT_TPC_GPC0..5` (`0x021c38..4c`) | `3f, 30, 30, 30, 30, 30` (20 TPCs / 40 SMs) | `3f, 30, 30, 30, 30, 30` (20 TPCs / 40 SMs) |
| `STAT_FBP` (`0x021d38`) | `0x000000f0` (256-bit GDDR6) | `0x000000f0` (256-bit GDDR6) |
| ECC / Usable VRAM | Disabled / `15.6 GiB` (`16384 MiB`) | Enabled / `14.6 GiB` (`15360 MiB`) |
| Clocks under load (SM / Mem) | `1590 MHz` / `5000 MHz` (`P0`, throttle `0x0`) | `1590 MHz` / `5000 MHz` (`P0`, throttle `0x0`) |
| Power draw / TDP under `mmapeak` | `50.4–50.7 W` / `70 W` (locked) | `65.6–66.3 W` / `70 W` |

### 2.2 BAR0 OTP fuse & `FEAT` register proof (pre-unlock)

Each 3-bit `OPT_SM_SPEED_SELECT` fuse encodes an issue-rate divider of $1 / 2^n$ (`0` = full rate, `1` = 1/2, `2` = 1/4):

| Turing BAR0 Offset | Register / Fuse | Unit Governed | **T4G (locked)** | **Tesla T4** | Effective T4G Rate |
|---|---|---|---:|---:|---|
| `0x021224` | `FUSE_SS_DP` | Scalar FP64 | `0x00000000` | `0x00000000` | 1× (full) |
| `0x02159c` | `FUSE_SS_FFMA` | Scalar FP32 FMA | `0x00000000` | `0x00000000` | 1× (full) |
| `0x0217d4` | `FUSE_SS_FMLA16` | FP16 Tensor (FP16 acc) | **`0x00000002`** | `0x00000000` | **1/4 (÷4)** |
| `0x0217d8` | `FUSE_SS_FMLA32` | FP16 Tensor (FP32 acc) | **`0x00000002`** | `0x00000000` | **1/4 (÷4)** |
| `0x0217dc` | `FUSE_SS_IMLA0` | Integer Tensor (`IMLA0`) | **`0x00000002`** | `0x00000000` | **1/4 (÷4)** |
| `0x0217e0` | `FUSE_SS_IMLA1` | Integer Tensor (`IMLA1`) | **`0x00000002`** | `0x00000000` | **1/4 (÷4)** |
| `0x0217e4` | `FUSE_SS_IMLA2` | Integer Tensor (`IMLA2`) | **`0x00000002`** | `0x00000000` | **1/4 (÷4)** |
| `0x0217e8` | `FUSE_SS_IMLA3` | Integer Tensor (`IMLA3`) | `0x00000000` | `0x00000000` | 1× (full) |
| `0x0217ec` | `FUSE_SS_IMLA4` | Integer Tensor (`IMLA4`) | **`0x00000002`** | `0x00000000` | **1/4 (÷4)** |
| `0x0213f0` | `FEATURE_FUSES_OVERRIDE_DISABLE` | Override disable fuse | `0x00000000` | `0x00000000` | Override allowed |
| `0x409650` | `FEAT_PLM` | FEAT privilege level mask | `0xffffff8f` | `0xffffff8f` | L3-writable (`0x8f`) |
| `0x409664` | `FEAT_SS0` | Speed override 0..7 | `0x00000000` | `0x00400000` | No override bit (`bit 3 = 0`) |
| `0x40966c` | `FEAT_SS1` | Speed override 8 | `0x00000006` | `0x00000000` | No override bit (`bit 3 = 0`) |
| `0x409668` | `FEAT_READOUT` | Active SM speed readout | **`0x00824112`** | `0x00000000` | Six ÷4 units active |

Bit-exact decode of `FEAT_READOUT = 0x00824112`:

```text
[2:0]   FMLA16 = 2 (÷4)   -> 0x00000002
[5:3]   IMLA0  = 2 (÷4)   -> 0x00000010
[6]     DP     = 0 (1x)   -> 0x00000000
[9:7]   FMLA32 = 2 (÷4)   -> 0x00000100
[12:10] FFMA   = 0 (1x)   -> 0x00000000
[15:13] IMLA1  = 2 (÷4)   -> 0x00004000
[18:16] IMLA2  = 2 (÷4)   -> 0x00020000
[21:19] IMLA3  = 0 (1x)   -> 0x00000000
[24:22] IMLA4  = 2 (÷4)   -> 0x00800000
---------------------------------------
Bitwise OR                =  0x00824112
```

Because `FEAT_SS0 & 0x88888888 == 0` and `FEAT_SS1 & 0x8 == 0`, no VBIOS or driver override is active: the 1/4-rate cap comes directly from the OTP fuses. Flashing a Tesla T4 VBIOS cannot clear OTP fuses, but writing `FEAT_SS0 = 0x88888888` and `FEAT_SS1 = 0x8` after opening `FEAT_PLM` overrides all nine selectors to full rate (`FEAT_READOUT = 0x00000000`).

---

## 3. Why Vanilla `gpu-unlock` (`v2.0.0`) Failed & What Was Changed

Vanilla `Zagitta/gpu-unlock` `v2.0.0` (`7eb51bc`) fails on Turing / T4G for three layers of reasons:

1. **Turing (`TU10x`) booter/loader bugs in `v2.0.0`** — resolved by merging upstream PR [`Zagitta/gpu-unlock#294`](https://github.com/Zagitta/gpu-unlock/pull/294) (`5247c22`, `c2c55d8`, `9422be4`, `326ba8f`):
   - `falcon.c`: set `FBIF_CTL |= ALLOW_PHYS_NO_CTX` (`bit 7`), clear `DMACTL = 0`, poll `DMACTL & 0x6 == 0` for the TU10x IMEM/DMEM scrub, and tolerate `HALTED` right after reset on `gu_falcon_direct()`.
   - `recipes.c`: replace the broken GA102-ported 6-write payload (which spun at `0x7bbc` / `MAILBOX0=0x47` without releasing ACR mutex 3) with the Turing **two-write chain** (`tu102-v67-2w`), writing `FEAT_PLM (0x409650) = 0xffffffff` and `WPR2_ADDR_HI (0x1fa828) = 0x00000000`, releasing ACR mutex 3, and exiting cleanly (`MAILBOX0 = 0`).
   - `unlock_610.c`: tolerate `0xbadf....` on Turing PLMs before the Booter runs, skip host `restore_frts()`, and skip PCIe FLR on Turing (`stage=flr_skipped`) so selectors are not wiped.
2. **Missing T4G PCI Device ID (`0x1eb4`)** — fixed in `kernel/gpu_unlock/recipes.c`:
   - Added `TU104(0x1eb4)` to `cards[]`.
3. **Missing PCIe FLR capability on T4G PF (`error=-95` / `-EOPNOTSUPP`)** — fixed in `kernel/gpu_unlock/unlock_610.c`:
   - The T4G SR-IOV Physical Function reports `PCI_EXP_DEVCAP = 0x012c8de1` (`PCI_EXP_DEVCAP_FLR` bit 28 = `0`).
   - Although Turing skips FLR (`stage=flr_skipped`), `unlock_transaction_claim()` unconditionally required `PCI_EXP_DEVCAP_FLR`, aborting immediately with `-95`.
   - Patched `unlock_transaction_claim()` to skip the `PCI_DEV_FLAGS_NO_FLR_RESET` / `PCI_EXP_DEVCAP_FLR` check when `work->card->family->turing_layout` is true.
4. **Ubuntu 26.04 uses `dracut` (not `initramfs-tools`)**:
   - Installing `/usr/lib/dracut/dracut.conf.d/gpu-unlock.conf` (`force_drivers+=" gpu_unlock "`) and regenerating `/boot/initrd.img-$(uname -r)` with `dracut --force` is required so `rd.driver.pre=gpu_unlock` runs ahead of `nvidia.ko.zst`.

---

## 4. How to Apply the Mods on a T4G Linux Host

### Prerequisites
- Linux with kernel headers and `dkms` installed (tested on **Ubuntu 26.04**, kernel **`7.0.0-48-generic`**, NVIDIA driver **`580.196.07`**).
- Secure Boot disabled (or MOK key enrolled for DKMS signing).
- Local/physical console access recommended for the first cold boot.

### Step 1: Clone this fork and prepare firmware assets

```sh
git clone https://github.com/AnaOnTram/gpu-unlock.git
cd gpu-unlock
```

Choose **one** of the two ways to install the `610.43.03` firmware assets:

- **Option A — Build & install packages online (standard):**
  ```sh
  make install
  ```
- **Option B — Manual DKMS + `dracut` install (e.g. Ubuntu 26.04 or reusing an existing `gpu-unlock-firmware_2.0.0_all.deb`):**
  ```sh
  # If building firmware locally (downloads NVIDIA 610.43.03 inputs):
  make assets
  sudo make install-firmware

  # Or if you already have gpu-unlock-firmware_2.0.0_all.deb from another machine:
  sudo dpkg -i gpu-unlock-firmware_2.0.0_all.deb

  # Install and build the patched DKMS module:
  sudo rm -rf /usr/src/gpu-unlock-2.0.0
  sudo make install-dkms
  sudo dkms remove -m gpu-unlock -v 2.0.0 --all 2>/dev/null || true
  sudo dkms add -m gpu-unlock -v 2.0.0
  sudo dkms build -m gpu-unlock -v 2.0.0 -k "$(uname -r)"
  sudo dkms install -m gpu-unlock -v 2.0.0 -k "$(uname -r)"
  ```

### Step 2: Install initramfs hook & rebuild initramfs

Check which initramfs generator your distro uses (`/etc/kernel/postinst.d/`):

- **Ubuntu 26.04 / Fedora / `dracut`:**
  ```sh
  sudo make install-dracut
  sudo cp -p "/boot/initrd.img-$(uname -r)" "/boot/initrd.img-$(uname -r).pre-gpu-unlock.bak"
  sudo dracut --force "/boot/initrd.img-$(uname -r)" "$(uname -r)"

  # Verify gpu_unlock.ko, Turing firmware, and rd.driver.pre=gpu_unlock are present:
  lsinitrd "/boot/initrd.img-$(uname -r)" | grep -E "gpu_unlock|gpu-unlock"
  ```
- **Ubuntu 24.04 / Debian / `initramfs-tools`:**
  ```sh
  sudo make install-initramfs-tools
  sudo update-initramfs -u -k "$(uname -r)"
  ```

### Step 3: Enable target PCI address in GRUB

Find your T4G PCI address:
```sh
lspci -D -d 10de:1eb4
# Example: 0000:01:00.0 3D controller: NVIDIA Corporation TU104GL [T4G] (rev a1)
```

Back up `/etc/default/grub`, expose a 5-second menu for safe fallback, and add `gpu_unlock.targets=0000:01:00.0` (replace with your bus ID; optionally include `gpu_unlock.dyndbg=+p` on first boot for detailed stage logs):

```sh
sudo cp -p /etc/default/grub /etc/default/grub.pre-gpu-unlock.bak
sudo sed -i -E 's/^GRUB_TIMEOUT_STYLE=.*/GRUB_TIMEOUT_STYLE=menu/' /etc/default/grub
sudo sed -i -E 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=5/' /etc/default/grub
sudo sed -i -E 's|^GRUB_CMDLINE_LINUX_DEFAULT=.*|GRUB_CMDLINE_LINUX_DEFAULT="quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p"|' /etc/default/grub
sudo update-grub
```

### Step 4: Cold power-off and power-on

Perform a **full shutdown (`sudo shutdown -h now`) and cold power-on** — not a warm `reboot` — so the GPU enters boot with `WPR2_ADDR_HI == 0`.

### Step 5: Verify the unlock

```sh
# 1. Check kernel unlock logs:
sudo journalctl -k -b | grep -E 'gpu_unlock|NVRM'

# 2. Verify BAR0 FEAT_READOUT == 0x00000000 (read-only):
sudo python3 -c '
import mmap, struct
with open("/sys/bus/pci/devices/0000:01:00.0/resource0", "rb") as f:
    m = mmap.mmap(f.fileno(), 0x410000, prot=mmap.PROT_READ)
    for name, off in [("FEAT_PLM", 0x409650), ("FEAT_SS0", 0x409664), ("FEAT_READOUT", 0x409668), ("FEAT_SS1", 0x40966c)]:
        print(f"{name:14s} @ 0x{off:06x} = 0x{struct.unpack(\"<I\", m[off:off+4])[0]:08x}")
'

# 3. Verify peak Tensor throughput with mmapeak:
~/mmapeak/build/mmapeak -t 2.0
```

### Rollback / disabling
- **One-off boot bypass**: press `e` in the GRUB menu and remove `gpu_unlock.targets=...` from the `linux` line.
- **Permanent disable**: remove `gpu_unlock.targets=...` from `/etc/default/grub` and run `sudo update-grub`, or restore `/etc/default/grub.pre-gpu-unlock.bak` and `/boot/initrd.img-$(uname -r).pre-gpu-unlock.bak`.

---

## 5. Complete Verification Logs

### 5.1 Pre-unlock `mmapeak` — NVIDIA T4G (`10de:1eb4`, locked)

```text
----------------------------------------
Device 0: NVIDIA T4G
  Compute capability: 7.5
  Total global memory: 15.6 GiB
  Multiprocessor count: 40
Running benchmarks with target time: 5.0 seconds

======================================== INT ========================================
- mma_s4s4s32_8_8_32
run: 3607.1 ms 64.0 T(fl)ops
- mma_s8s8s32_16_16_16
run: 4996.3 ms 32.0 T(fl)ops
- mma_s8s8s32_32_8_16
run: 4996.3 ms 32.0 T(fl)ops

---------------------------------------- FP16 ----------------------------------------
- mma_f16f16f16_16_16_16
run: 4999.2 ms 16.0 T(fl)ops
- mma_f16f16f16_32_8_16
run: 4999.2 ms 16.0 T(fl)ops
- mma_f16f16f32_16_16_16
run: 4999.2 ms 16.0 T(fl)ops
- mma_f16f16f32_32_8_16
run: 4985.6 ms 16.1 T(fl)ops

---------------------------------------- FP32 ----------------------------------------
- fma_fp32 (scalar)
fma_fp32: 5637.0 ms 6.6 T(fl)ops

---------------------------------------- FP64 ----------------------------------------
- fma_fp64 (scalar)
fma_fp64: 4945.6 ms 0.2 T(fl)ops
```

### 5.2 Reference `mmapeak` — Stock Tesla T4 (`10de:1eb8`)

```text
----------------------------------------
Device 0: Tesla T4
  Compute capability: 7.5
  Total global memory: 14.6 GiB
  Multiprocessor count: 40
Running benchmarks with target time: 5.0 seconds

======================================== INT ========================================
- mma_s4s4s32_8_8_32
run: 2536.6 ms 219.2 T(fl)ops
- mma_s8s8s32_16_16_16
run: 4998.5 ms 127.0 T(fl)ops
- mma_s8s8s32_32_8_16
run: 5000.0 ms 127.0 T(fl)ops

---------------------------------------- FP16 ----------------------------------------
- mma_f16f16f16_16_16_16
run: 4998.4 ms 63.8 T(fl)ops
- mma_f16f16f16_32_8_16
run: 4985.0 ms 63.8 T(fl)ops
- mma_f16f16f32_16_16_16
run: 4998.5 ms 63.8 T(fl)ops
- mma_f16f16f32_32_8_16
run: 4996.8 ms 63.9 T(fl)ops

---------------------------------------- FP32 ----------------------------------------
- fma_fp32 (scalar)
fma_fp32: 5384.4 ms 6.8 T(fl)ops

---------------------------------------- FP64 ----------------------------------------
- fma_fp64 (scalar)
fma_fp64: 4954.2 ms 0.2 T(fl)ops
```

### 5.3 Failure log before Turing FLR claim-check patch (`error=-95`)

Before patching `unlock_transaction_claim()` in `kernel/gpu_unlock/unlock_610.c`, PR `#294` + `TU104(0x1eb4)` failed at `PCI_EXP_DEVCAP` (`0x012c8de1`, bit 28 = `0`):

```text
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: failure unlock_transaction_claim:662 error=-95 family=TU102/TU104/TU106 payload=tu102-v67-2w state=0 index=0 attempt=0 target=0x0 value=0x0 last_mmio=0x0:0x0 valid=0 bar=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: pci cmd=0x0 original=0x0 pm=0 devsta=0x19 trpnd=0 bars=0x0,0x0,0x0,0x0,0x0,0x0 last_pci=1:0x4:0x12c8de1:0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=handoff ret=-95 state=0 retained=0 pages=0/0 cleanup=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: unlock failed (-95)
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: NVRM: loading NVIDIA UNIX x86_64 Kernel Module  580.196.07  Wed Oct  7 19:57:28 UTC 2026
```

### 5.4 Successful unlock boot log (`journalctl -b 0`, cold boot)

```text
Dec 24 19:41:22 ThinkStation-P3-Tiny dracut-cmdline[265]: Using kernel command line parameters:  rd.driver.pre=gpu_unlock root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 rootfstype=ext4 rootflags=rw,relatime,stripe=64   BOOT_IMAGE=/boot/vmlinuz-7.0.0-48-generic root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 ro quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p crashkernel=2G-4G:320M,4G-32G:512M,32G-64G:1024M,64G-128G:2048M,128G-:4096M
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: loading out-of-tree module taints kernel.
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=claim device=0x1eb4 family=TU102/TU104/TU106 cmd=0x0 original=0x0 bar_len=0x1000000 region=1 enabled=1 master=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=layout fb=0x400000000 vga=0x3fff00000 frts=0x100000 wpr=0x3f8900000..0x3fff00000 boot=0x3ffdff000 gsp=0x3fe200000 heap=0x3f8a00000
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=dma booter=59136 payload=0xfa00 pages=7179 meta=0xfffdf000 sig=0xfffe0000 stock=0xfffde000 boot=0xfffdd000
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=gfw plm=0xffffff8f ss0=0x0 ss1=0x6 wpr2_hi=0x0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM chain: pos=0x0 data=0x52494350 bytes=62464 type=0x0 last=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM chain: pos=0xf400 data=0x5344504e bytes=51200 type=0xe0 last=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM chain: pos=0x1bc00 data=0x5344504e bytes=132608 type=0xe0 last=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM chain: pos=0x3c200 data=0x5344504e bytes=6656 type=0x70 last=128
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM expansion: base=0xf400 ext=0xf400 adjust=0x0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM BIT: offset=0x1b0 size=12 stride=6 tokens=17 adjust=0x0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: ROM ucode table: offset=0xf554 version=1 header=6 stride=6 entries=16
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: FWSEC descriptor: offset=0x2baa4 ROM_bytes=1048576 header=0x3c0201
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: FWSEC interface: offset=0xa0 version=1 header=4 stride=8 entries=2 FRTS=0x3ffe00000
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: FWSEC mapper: version=3 size=64 cmd_offset=0x250 cmd_size=64
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: FWSEC mapper offset=0x1f0 init_before=0x0 cmd_off=0x250 cmd_size=0x40
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: FWSEC mapper patched init=0x15 cmd0=0x1 cmd4=0x18
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=fwsec version=2 fuse=0x0 ver=0 scratch=0x0 wpr2_raw=0x3ffe000:0x3ffee00 frts=0x3ffe000:0x3ffee00
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=publish meta=0xfffdf000 sig=0xfffe0000 size=0xfa00 radix=0xfffdc000
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: pass=1/2 attempt=1 target=0x409650 value=0xffffffff before=0xffffff8f after=0xffffffff wpr2=0x3f89000:0x0 reset_plm=0xff mbox=0x0:0x0 ret=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: pass=2/2 attempt=1 target=0x1fa828 value=0x0 before=0xffffff8f after=0x0 wpr2=0x3f89000:0x0 reset_plm=0xff mbox=0x0:0x0 ret=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=host ss0=0x88888888 ss1=0x8 plm_feat=0xffffffff plm_wpr_cfg=0xbadf5040
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=flr_skipped (Turing clean handoff) ss0=0x88888888 ss1=0x8 readout=0x0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=handoff ret=0 state=4 retained=0 pages=0/7179 cleanup=0
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: unlocked
Dec 24 19:41:23 ThinkStation-P3-Tiny kernel: NVRM: loading NVIDIA UNIX x86_64 Kernel Module  580.196.07  Wed Oct  7 19:57:28 UTC 2026
```

### 5.5 Post-unlock BAR0 readout (after `nvidia` `580.196.07` GSP-RM loaded)

```text
FEAT_PLM       @ 0x409650 = 0xffffffff
FEAT_SS0       @ 0x409664 = 0x88888888
FEAT_READOUT   @ 0x409668 = 0x00000000
FEAT_SS1       @ 0x40966c = 0x00000008
WPR2_LO        @ 0x1fa824 = 0x03f75000
WPR2_HI        @ 0x1fa828 = 0x03ffee00
```

### 5.6 Post-unlock `mmapeak` — NVIDIA T4G (`10de:1eb4`, unlocked)

```text
----------------------------------------
Device 0: NVIDIA T4G
  Compute capability: 7.5
  Total global memory: 15.6 GiB
  Multiprocessor count: 40
Running benchmarks with target time: 2.0 seconds

======================================== INT ========================================
- mma_s4s4s32_8_8_32
run: 1366.0 ms 219.3 T(fl)ops
- mma_s8s8s32_16_16_16
run: 2012.1 ms 126.2 T(fl)ops
- mma_s8s8s32_32_8_16
run: 2015.4 ms 125.9 T(fl)ops

---------------------------------------- FP16 ----------------------------------------
- mma_f16f16f16_16_16_16
run: 1995.8 ms 63.8 T(fl)ops
- mma_f16f16f16_32_8_16
run: 1997.3 ms 63.9 T(fl)ops
- mma_f16f16f32_16_16_16
run: 2008.2 ms 62.6 T(fl)ops
- mma_f16f16f32_32_8_16
run: 2007.6 ms 62.5 T(fl)ops

---------------------------------------- FP32 ----------------------------------------
- fma_fp32 (scalar)
fma_fp32: 2173.6 ms 6.6 T(fl)ops

---------------------------------------- FP64 ----------------------------------------
- fma_fp64 (scalar)
fma_fp64: 1980.0 ms 0.2 T(fl)ops
```

### 5.7 Before / After summary table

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
