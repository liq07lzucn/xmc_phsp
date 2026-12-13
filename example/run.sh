#!/bin/sh
# ---------------------------------------------------------------------------
# Minimal runnable XVMC 1.0 example (classic card-format input).
#
#   patient/plan.vmc  -- 10 x 10 x 10 cm water phantom, one 6 MeV photon beam
#   dat/              -- XVMC 1.0 runtime data (water.data, compton.data,
#                        pair.data, tot_pair.data), synthesised by tools/gen_dat.py
#
# XVMC_HOME must point to the directory that CONTAINS the dat/ folder.
# ---------------------------------------------------------------------------
set -e

HERE=$(cd "$(dirname "$0")" && pwd)

export XVMC_HOME="$HERE"       # -> $XVMC_HOME/dat/water.data etc.
export XVMC_WORK="$HERE"       # -> $XVMC_WORK/patient/plan.vmc  (input and output)

XVMC_BIN=${XVMC_BIN:-/tmp/xmcrepo/build/xvmc}   # compiled XVMC 1.0 binary
if [ ! -x "$XVMC_BIN" ]; then
  echo "XVMC binary '$XVMC_BIN' not found - set XVMC_BIN=/path/to/xvmc" >&2
  exit 1
fi

cd "$HERE"
echo "XVMC_HOME = $XVMC_HOME"
echo "XVMC_WORK = $XVMC_WORK"
exec "$XVMC_BIN" patient plan
