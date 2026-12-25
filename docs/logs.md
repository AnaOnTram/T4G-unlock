# NVIDIA T4G (`10de:1eb4`) Verification Logs

Complete raw logs from diagnosing, patching, and verifying the 4× Tensor Core unlock on **ThinkStation P3 Tiny** (`Ubuntu 26.04`, kernel `7.0.0-48-generic`, NVIDIA driver `580.196.07`).

---

## 1. Before / After Summary Table

| Benchmark | T4G Locked | T4G Unlocked | Speedup | Stock Tesla T4 (`10de:1eb8`) |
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

---

## 2. Pre-Unlock BAR0 Dump (Locked T4G)

```text
PMC_BOOT_0         @ 0x000000 = 0x164000a1
TU102_FB_RANGE     @ 0x100ce0 = 0x00000209
VGA_WORKSPACE      @ 0x625f04 = 0xbadf1301
GFW_PLM            @ 0x118128 = 0xffffff8f
GFW_BOOT           @ 0x118234 = 0x000003ff
WPR_CFG_PLM        @ 0x1fa7cc = 0xbadf5040
WPR2_LO            @ 0x1fa824 = 0x03f75000
WPR2_HI            @ 0x1fa828 = 0x03ffee00
FEAT_PLM           @ 0x409650 = 0xffffff8f
FEAT_SS0           @ 0x409664 = 0x00000000
FEAT_READOUT       @ 0x409668 = 0x00824112
FEAT_SS1           @ 0x40966c = 0x00000006
FUSE_OVR_DIS_213f0 @ 0x0213f0 = 0x00000000
PCIE_DEVID_214d8   @ 0x0214d8 = 0x00001eb4
PCIE_DEVIDB_2156c  @ 0x02156c = 0x00001ef4
STATUS_OPT_GPC     @ 0x021c1c = 0x00000001
STAT_FBP           @ 0x021d38 = 0x000000f0
FUSE_SS_FMLA16     @ 0x0217d4 = 0x00000002
FUSE_SS_FMLA32     @ 0x0217d8 = 0x00000002
FUSE_SS_IMLA0      @ 0x0217dc = 0x00000002
FUSE_SS_IMLA1      @ 0x0217e0 = 0x00000002
FUSE_SS_IMLA2      @ 0x0217e4 = 0x00000002
FUSE_SS_IMLA4      @ 0x0217ec = 0x00000002
FUSE_SEC2_UCODE1   @ 0x824140 = 0xbadf5040
FUSE_GSP_UCODE1    @ 0x8241c0 = 0xbadf5040
SEC2_RESET_PLM     @ 0x8403c4 = 0x000000ef
```

---

## 3. Pre-Unlock `mmapeak` — NVIDIA T4G (`10de:1eb4`, locked)

Clocks under load: `1590 MHz` SM, `5000 MHz` Mem, `50.38–50.67 W` / `70.00 W`, `45–47°C`, `P0`, `clocks_event_reasons.active = 0x0`.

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

---

## 4. Reference `mmapeak` — Stock Tesla T4 (`10de:1eb8`)

Clocks under load: `1590 MHz` SM, `5000 MHz` Mem, `65.62–66.28 W` / `70.00 W`, `37–42°C`, `P0`, `clocks_event_reasons.active = 0x0`.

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

---

## 5. Failure Boot Log Before FLR Claim-Check Patch (`error=-95`)

PR `#294` + `TU104(0x1eb4)` before patching `unlock_transaction_claim()`: failed because `PCI_EXP_DEVCAP = 0x012c8de1` has `PCI_EXP_DEVCAP_FLR` (bit 28) = `0`.

```text
Dec 24 19:37:29 ThinkStation-P3-Tiny kernel: Command line: BOOT_IMAGE=/boot/vmlinuz-7.0.0-48-generic root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 ro quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p crashkernel=2G-4G:320M,4G-32G:512M,32G-64G:1024M,64G-128G:2048M,128G-:4096M
Dec 24 19:37:30 ThinkStation-P3-Tiny dracut-cmdline[268]: Using kernel command line parameters:  rd.driver.pre=gpu_unlock root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 rootfstype=ext4 rootflags=rw,relatime,stripe=64   BOOT_IMAGE=/boot/vmlinuz-7.0.0-48-generic root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 ro quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p crashkernel=2G-4G:320M,4G-32G:512M,32G-64G:1024M,64G-128G:2048M,128G-:4096M
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: gpu_unlock: loading out-of-tree module taints kernel.
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: gpu_unlock: module verification failed: signature and/or required key missing - tainting kernel
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: failure unlock_transaction_claim:662 error=-95 family=TU102/TU104/TU106 payload=tu102-v67-2w state=0 index=0 attempt=0 target=0x0 value=0x0 last_mmio=0x0:0x0 valid=0 bar=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: boot reset_plm=0x0 ctl=0x0 engine=0x0 fhstate=0x0 mbox=0x0:0x0 acr=0x0 csberr=0x0 ok=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: wpr2 lo=0x0 hi=0x0 start=0x0 end=0x20000 frts=0x0:0x0 saved=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: plm feat=0x0 rd=0x0 wr=0x0 src=0x0 rv=0 wv=0 wpr_cfg=0x0 wpr=0x0 lock=0x0 ss0=0x0 ss1=0x0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: pci cmd=0x0 original=0x0 pm=0 devsta=0x19 trpnd=0 bars=0x0,0x0,0x0,0x0,0x0,0x0 last_pci=1:0x4:0x12c8de1:0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: resources retained=0 pages=0/0 dma_saved=0x0/0x0 dma_now=0x0/0xffffffff firmware_started=0 master=0 quiesced=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: stage=handoff ret=-95 state=0 retained=0 pages=0/0 cleanup=0
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: pci 0000:01:00.0: gpu_unlock: unlock failed (-95)
Dec 24 19:37:30 ThinkStation-P3-Tiny kernel: NVRM: loading NVIDIA UNIX x86_64 Kernel Module  580.196.07  Wed Oct  7 19:57:28 UTC 2026
```

---

## 6. Successful Cold-Boot Log (`journalctl -b 0`)

```text
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: Command line: BOOT_IMAGE=/boot/vmlinuz-7.0.0-48-generic root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 ro quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p crashkernel=2G-4G:320M,4G-32G:512M,32G-64G:1024M,64G-128G:2048M,128G-:4096M
Dec 24 19:41:22 ThinkStation-P3-Tiny dracut-cmdline[265]: Using kernel command line parameters:  rd.driver.pre=gpu_unlock root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 rootfstype=ext4 rootflags=rw,relatime,stripe=64   BOOT_IMAGE=/boot/vmlinuz-7.0.0-48-generic root=UUID=fbfce93b-c5a8-4bf1-a21b-42c6ed339ee2 ro quiet splash gpu_unlock.targets=0000:01:00.0 gpu_unlock.dyndbg=+p crashkernel=2G-4G:320M,4G-32G:512M,32G-64G:1024M,64G-128G:2048M,128G-:4096M
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: loading out-of-tree module taints kernel.
Dec 24 19:41:22 ThinkStation-P3-Tiny kernel: gpu_unlock: module verification failed: signature and/or required key missing - tainting kernel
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

---

## 7. Post-Unlock BAR0 Readout (after `nvidia` `580.196.07` GSP-RM loaded)

```text
FEAT_PLM       @ 0x409650 = 0xffffffff
FEAT_SS0       @ 0x409664 = 0x88888888
FEAT_READOUT   @ 0x409668 = 0x00000000
FEAT_SS1       @ 0x40966c = 0x00000008
WPR2_LO        @ 0x1fa824 = 0x03f75000
WPR2_HI        @ 0x1fa828 = 0x03ffee00
```

---

## 8. Post-Unlock `mmapeak` — NVIDIA T4G (`10de:1eb4`, unlocked)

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
