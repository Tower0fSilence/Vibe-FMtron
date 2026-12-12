#!/bin/sh
# Build VIBE FMTRON: generate the sample bank first when missing (needs your local DecenTron library,
# see tools/gen_samples.py), then the stock SDK build.
set -e
cd "$(dirname "$0")/.."
[ -f vibe-fmtron/samples_data.h ] || python3 tools/gen_samples.py
[ -f vibe-fmtron/samples_data.h ] || { echo "samples_data.h missing and generation failed (DecenTron library not found: set FMTRON_DECENTRON)"; exit 1; }
sh tools/build.sh vibe-fmtron
