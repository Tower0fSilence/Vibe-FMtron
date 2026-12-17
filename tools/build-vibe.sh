#!/bin/sh
# Build VIBE FMTRON: generate the sample bank first when missing (needs the local CC0 source
# checkouts, see tools/gen_samples.py), then the stock SDK build.
set -e
cd "$(dirname "$0")/.."
[ -f vibe-fmtron/samples_data.h ] || python3 tools/gen_samples.py
[ -f vibe-fmtron/samples_data.h ] || { echo "samples_data.h missing and generation failed (CC0 sources not found: set FMTRON_CC0)"; exit 1; }
OPT="${OPT:--Os}" LDFLAGS="${LDFLAGS:---export=VB_BLOB --export=VB_ZONES --export=VB_INSTS}" sh tools/build.sh vibe-fmtron   # -Os: the full multisampled bank must stay under the 4 MB wasm ceiling; the exports let the bank editor patch the tables
