#!/bin/bash
# mkexe.sh OPEN_BFME_1_DIR RETAIL_EXE : build build/fast2.exe, the headless test runner
set -eu; cd "$(dirname "$0")/.."; mkdir -p build
export WINEPREFIX=${WINEPREFIX:-$PWD/.wine-build} WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml=" DISPLAY=
nice python3 bench/build_exe.py fast2 "$PWD/build/fast2.exe" "$1" "$2" | tail -2
