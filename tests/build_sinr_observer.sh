#!/usr/bin/env bash
# Source OMNeT++, INET and Simu5G first. No dependency checkout is modified.
set -euo pipefail
study_root=$(cd "$(dirname "$0")/.." && pwd)
: "${SIMU5G_ROOT:?Source Simu5G/setenv first}"
: "${INET_ROOT:?Source INET/setenv first}"
observer_build=${1:?Usage: bash tests/build_sinr_observer.sh ABSOLUTE_BUILD_DIR [release|debug]}
observer_mode=${2:-release}
case "$observer_build" in /*) ;; *) echo "Build directory must be absolute" >&2; exit 2 ;; esac
case "$observer_mode" in release) observer_suffix= ;; debug) observer_suffix=_dbg ;; *) exit 2 ;; esac
mkdir -p "$observer_build"
cp "$study_root/simulations/diagnostics/NtnSinrObserver.cc" "$observer_build/NtnSinrObserver.cc"
cd "$observer_build"
opp_makemake -f --make-so -o sinr_observer -DINET_IMPORT \
    -I"$SIMU5G_ROOT/src" -I"$INET_ROOT/src" \
    -L"$SIMU5G_ROOT/src" -l"simu5g$observer_suffix" \
    -L"$INET_ROOT/src" -l"INET$observer_suffix"
make MODE="$observer_mode" -j2
