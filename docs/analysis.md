# NVIDIA T4G (`10de:1eb4`) Hardware Constraint Analysis

This document explains **why** the NVIDIA T4G (`10de:1eb4`, `TU104GL`) runs Tensor Core math at 1/4 speed out of the box, proves it is a factory **OTP silicon fuse** (not a VBIOS setting), and documents the exact software changes needed to override it.

For raw command outputs, boot logs, and benchmarks, see [`logs.md`](logs.md).

---

## 1. Silicon Comparison: T4G vs. Stock Tesla T4

Read-only BAR0 inspection shows both cards share the **exact same `TU104` rev A1 die, 40-SM floorsweep, and 256-bit GDDR6 layout**:

| Property | NVIDIA T4G (`ThinkStation-P3-Tiny`) | Stock Tesla T4 (reference) |
|---|---|---|
| PCI Device / Subsystem ID | `0x1EB410DE` / `0x157D10DE` | `0x1EB810DE` / `0x12A210DE` |
| Board / GPU Part Number | `900-2G183-A820-001` / `1EB4-884-A1` | `900-2G183-0000-000` / `1EB8-895-A1` |
| VBIOS | `90.04.AF.00.02` | `90.04.96.00.01` |
| `PMC_BOOT_0` (`0x000000`) | `0x164000a1` (`TU104` A1) | `0x164000a1` (`TU104` A1) |
| `STATUS_OPT_GPC` (`0x021c1c`) | `0x00000001` (GPC0 off, 5 active) | `0x00000001` (GPC0 off, 5 active) |
| `STATUS_OPT_TPC_GPC0..5` (`0x021c38..4c`) | `3f, 30, 30, 30, 30, 30` (20 TPCs / 40 SMs) | `3f, 30, 30, 30, 30, 30` (20 TPCs / 40 SMs) |
| `STAT_FBP` (`0x021d38`) | `0x000000f0` (256-bit GDDR6) | `0x000000f0` (256-bit GDDR6) |
| ECC / Usable VRAM | Disabled / `15.6 GiB` (`16384 MiB`) | Enabled / `14.6 GiB` (`15360 MiB`) |
| Clocks under load (SM / Mem) | `1590 MHz` / `5000 MHz` (`P0`, throttle `0x0`) | `1590 MHz` / `5000 MHz` (`P0`, throttle `0x0`) |
| Power draw / TDP under `mmapeak` | `50.4–50.7 W` / `70 W` (locked) | `65.6–66.3 W` / `70 W` |

The ~15 W lower power draw under identical `1590 MHz` SM / `5000 MHz` memory clocks (`clocks_event_reasons.active = 0x0`) confirms the T4G is **not** thermally or power throttled — its Tensor pipelines are rate-divided.

---

## 2. OTP Fuse & `FEAT` Register Proof (VBIOS vs. Silicon)

Each 3-bit `OPT_SM_SPEED_SELECT` fuse encodes an issue-rate divider of $1 / 2^n$ (`0` = full rate, `1` = 1/2, **`2` = 1/4**):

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
| `0x409664` | `FEAT_SS0` | Speed override 0..7 | `0x00000000` | `0x00400000` | No override (`bit 3 = 0`) |
| `0x40966c` | `FEAT_SS1` | Speed override 8 | `0x00000006` | `0x00000000` | No override (`bit 3 = 0`) |
| `0x409668` | `FEAT_READOUT` | Active SM speed readout | **`0x00824112`** | `0x00000000` | Six ÷4 units active |

### Bit-exact decode of `FEAT_READOUT = 0x00824112`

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

### Why VBIOS flashing cannot fix it
- `(FEAT_SS0 & 0x88888888) == 0` and `(FEAT_SS1 & 0x8) == 0` prove **no VBIOS or software override is active** at stock — the 1/4 cap comes directly from permanent OTP fuses.
- Flashing a Tesla T4 VBIOS cannot clear OTP fuses (and `nvflash` rejects the mismatched `0x1eb4` vs `0x1eb8` PCI/board IDs anyway).

### Why volatile `FEAT_SS0`/`FEAT_SS1` override works
- `FEATURE_FUSES_OVERRIDE_DISABLE` (`0x0213f0`) is `0x0`, so the override registers outrank the OTP fuses.
- `FEAT_PLM` (`0x409650`) is `0xffffff8f` (`bits[7:4] = 1000`, L3-writable) — identical to GeForce RTX 20-series cards, not the permanently closed `0x0f` gate seen on some workstation cards.
- Writing `FEAT_PLM = 0xffffffff` from the L3 SEC2 Booter context lets the host write `FEAT_SS0 = 0x88888888` and `FEAT_SS1 = 0x8` (`bit 3 = 1` override enable, `bits[2:0] = 0` full rate), resetting `FEAT_READOUT` to **`0x00000000`**.

---

## 3. Why Vanilla `gpu-unlock` (`v2.0.0`) Failed on T4G

Three independent issues blocked stock `Zagitta/gpu-unlock` `v2.0.0` (`7eb51bc`):

1. **Turing (`TU10x`) loader/booter bugs** — fixed by upstream [PR `#294`](https://github.com/Zagitta/gpu-unlock/pull/294) (`5247c22`–`326ba8f`):
   - `gu_falcon_loader()` omitted `FBIF_CTL |= ALLOW_PHYS_NO_CTX` (`bit 7`) and `DMACTL = 0`, causing `-110` timeout (`0x110100:0x0`).
   - Turing reports the IMEM/DMEM scrub in `DMACTL & 0x6`, not `HWCFG2` bit 12 — writing mid-scrub caused intermittent `-110` failures.
   - `gu_falcon_direct()` failed when `TU10x` SEC2 already read back `HALTED` (`0x10`) after reset.
   - The GA102-ported 6-write payload spun at `0x7bbc` (`MAILBOX0 = 0x47`) because it never released **ACR mutex 3**. PR `#294` replaces it with `tu102-v67-2w`: write `FEAT_PLM (0x409650) = 0xffffffff` and `WPR2_ADDR_HI (0x1fa828) = 0x0`, release ACR mutex 3 (`0x0e85`), and exit via `0x7ea4` (`MAILBOX0 = 0`).
   - `WPR_CFG_PLM` (`0x1fa7cc`) reads `0xbadf5040` on Turing, and host `restore_frts()` writes are dropped.
   - Running a post-unlock PCIe FLR wipes the selectors on Turing, so FLR must be skipped (`stage=flr_skipped`).
2. **Missing PCI Device ID (`0x1eb4`)**:
   - `kernel/gpu_unlock/recipes.c` only listed consumer `TU104` IDs (`0x1e81`–`0x1ec7`), so the T4G was ignored. Fixed by adding `TU104(0x1eb4)`.
3. **Missing PF-level PCIe FLR capability (`error=-95` / `-EOPNOTSUPP`)**:
   - The T4G SR-IOV Physical Function reports `PCI_EXP_DEVCAP = 0x012c8de1` (`PCI_EXP_DEVCAP_FLR` bit 28 = `0`).
   - `unlock_transaction_claim()` checked `PCI_EXP_DEVCAP_FLR` unconditionally, aborting before BAR0 mapping even though Turing skips FLR. Fixed in `kernel/gpu_unlock/unlock_610.c` by guarding the check with `if (!work->card->family->turing_layout ...)`.

---

## 4. T4G Host & VBIOS Compatibility Checks

- **VBIOS FWSEC-FRTS parser:** Verified offline against a 256 KiB dump of `PROM` (`0x300000`, VBIOS `90.04.AF.00.02`):
  - `gpu_unlock_vbios_fwsec()` → `ret=0` (`version=2`, `image_off=0x2bae0`, `image_size=0xae00`, `interface_off=0xa0`).
  - `gpu_unlock_fwsec_patch_frts()` → `ret=0`.
- **Headless `VGA_WORKSPACE` (`0x625f04`):** Reads `0xbadf1301` (`bit 3 = 0`), so `turing_layout` cleanly falls back to `usable_fb - 1 MiB`.
- **`TU102_FB_RANGE` (`0x100ce0`):** Reads `0x00000209`, decoding cleanly to 16 GiB (`0x400000000`).
- **Turing Booter signature:** `sec2_tu102` uses `num_sigs = 1`, so unreadable `FUSE_SEC2_UCODE1` / `FUSE_GSP_UCODE1` (`0xbadf5040`) do not block boot.
- **Intel VT-d / IOMMU:** Works cleanly with `iommu: Default domain type: Translated` because Linux allocates DMA buffers via `dma_alloc_coherent()`.
- **GSP-RM persistence:** Unlike datacenter Ampere SKUs (e.g. A10G in upstream PR `#415`), the unlocked T4G selectors **survive `nvidia` `580.196.07` GSP-RM load** without needing `NVreg_EnableGpuFirmware=0`.
- **Ubuntu 26.04 initramfs:** Uses `dracut` (not `initramfs-tools`), requiring `/usr/lib/dracut/dracut.conf.d/gpu-unlock.conf` (`rd.driver.pre=gpu_unlock`).
