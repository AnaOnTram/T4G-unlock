#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Read-only BAR0 register and OTP speed-fuse inspector for NVIDIA T4G (TU104)."""

from __future__ import annotations

import mmap
import struct
import sys
from pathlib import Path

PCI_DEVICES = Path("/sys/bus/pci/devices")
MAP_SIZE = 0x410000

REGS = (
    ("PMC_BOOT_0", 0x000000),
    ("FUSE_OVR_DIS", 0x0213F0),
    ("PCIE_DEVID", 0x0214D8),
    ("STATUS_OPT_GPC", 0x021C1C),
    ("STAT_FBP", 0x021D38),
    ("WPR2_LO", 0x1FA824),
    ("WPR2_HI", 0x1FA828),
    ("FEAT_PLM", 0x409650),
    ("FEAT_SS0", 0x409664),
    ("FEAT_READOUT", 0x409668),
    ("FEAT_SS1", 0x40966C),
)

SPEED_FUSES = (
    ("FUSE_SS_DP", 0x021224, "FP64"),
    ("FUSE_SS_FFMA", 0x02159C, "FP32"),
    ("FUSE_SS_FMLA16", 0x0217D4, "FP16->FP16"),
    ("FUSE_SS_FMLA32", 0x0217D8, "FP16->FP32"),
    ("FUSE_SS_IMLA0", 0x0217DC, "IMLA0"),
    ("FUSE_SS_IMLA1", 0x0217E0, "IMLA1"),
    ("FUSE_SS_IMLA2", 0x0217E4, "IMLA2"),
    ("FUSE_SS_IMLA3", 0x0217E8, "IMLA3"),
    ("FUSE_SS_IMLA4", 0x0217EC, "IMLA4"),
)

READOUT_FIELDS = (
    ("FMLA16", 0, 0x7),
    ("IMLA0", 3, 0x7),
    ("DP", 6, 0x1),
    ("FMLA32", 7, 0x7),
    ("FFMA", 10, 0x7),
    ("IMLA1", 13, 0x7),
    ("IMLA2", 16, 0x7),
    ("IMLA3", 19, 0x7),
    ("IMLA4", 22, 0x7),
)


def find_t4g() -> str | None:
    for dev in sorted(PCI_DEVICES.iterdir()):
        try:
            vendor = (dev / "vendor").read_text().strip().lower()
            device = (dev / "device").read_text().strip().lower()
        except OSError:
            continue
        if vendor == "0x10de" and device == "0x1eb4":
            return dev.name
    return None


def main() -> int:
    bdf = sys.argv[1] if len(sys.argv) > 1 else find_t4g()
    if not bdf:
        print("No NVIDIA T4G (10de:1eb4) found; pass a PCI BDF (e.g. 0000:01:00.0).", file=sys.stderr)
        return 1

    resource0 = PCI_DEVICES / bdf / "resource0"
    if not resource0.exists():
        print(f"Missing {resource0}", file=sys.stderr)
        return 1

    with resource0.open("rb") as f:
        mem = mmap.mmap(f.fileno(), MAP_SIZE, prot=mmap.PROT_READ)
        try:
            def rd(offset: int) -> int:
                return struct.unpack("<I", mem[offset : offset + 4])[0]

            print(f"=== {bdf} ({resource0}) ===")
            vals = {}
            for name, off in REGS:
                v = rd(off)
                vals[name] = v
                print(f"{name:14s} @ 0x{off:06x} = 0x{v:08x}")

            print("\n=== OPT_SM_SPEED_SELECT OTP fuses (1 / 2^n) ===")
            for name, off, unit in SPEED_FUSES:
                v = rd(off)
                rate = f"1/{1 << v}" if v < 6 else f"div={v}"
                print(f"{name:14s} @ 0x{off:06x} = 0x{v:08x}  ({unit}: {rate})")

            readout = vals["FEAT_READOUT"]
            print(f"\n=== FEAT_READOUT decode (0x{readout:08x}) ===")
            for name, shift, mask in READOUT_FIELDS:
                val = (readout >> shift) & mask
                if val:
                    print(f"  {name:6s} = {val} (1/{1 << val})")
            if readout == 0:
                print("  all 9 units at full rate (1x)")

            unlocked = (
                readout == 0
                and vals["FEAT_SS0"] == 0x88888888
                and vals["FEAT_SS1"] == 0x8
            )
            print(f"\nSTATUS: {'UNLOCKED' if unlocked else 'LOCKED'}")
        finally:
            mem.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
