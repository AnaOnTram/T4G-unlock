# Pinned 610.43.03 firmware

`make inputs` downloads the two NVIDIA inputs into the cache.
`make firmware` runs `extract_gsp.py` for the GSP ELFs and the NVIDIA license,
and `extract_boot_assets.py` for the signed SEC2 Booter bundles, Falcon loader,
and per-family GSP boot images/descriptors. Extracted NVIDIA bytes are
unchanged.

For the **NVIDIA T4G (`10de:1eb4`, `TU104`)**, the driver uses these Turing
firmware files from `/usr/lib/firmware/gpu-unlock/610.43.03/`:

- `booter_load_tu102.bin`
- `gsp_boot_tu102.bin`
- `gsp_boot_desc_tu102.bin`
- `sec2_bl_tu102.bin`
- `gsp_tu10x.bin`

The two-write Turing payload (`tu102-v67-2w`) is ordinary source code in
`kernel/gpu_unlock/recipes.c`, built per write by `payload.c`.

Python 3, `zstd`, and the pinned inputs are sufficient for extraction.
See [NOTICE.md](NOTICE.md) for provenance and licensing.
