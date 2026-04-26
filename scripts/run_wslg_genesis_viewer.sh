#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GENESIS_PYTHON="$REPO_ROOT/.venv/bin/python"
EXPECTED_GENESIS_INIT="$REPO_ROOT/genesis/__init__.py"
WSL_LIB_DIR="/usr/lib/wsl/lib"

fail() {
  local code="$1"
  shift
  echo "FAILED: ${code}"
  printf '%s\n' "$@"
  exit 1
}

usage() {
  echo "Usage: run_wslg_genesis_viewer.sh [--dry-run] <python-script> [script-args...]"
}

dry_run=0
if [[ "${1:-}" == "--dry-run" ]]; then
  dry_run=1
  shift
fi

if [[ $# -lt 1 ]]; then
  usage
  exit 2
fi

SCRIPT_PATH="$1"
shift

[[ -x "$GENESIS_PYTHON" ]] || fail "python-env-mismatch" \
  "Missing or non-executable interpreter: $GENESIS_PYTHON" \
  "Next action: repair /home/zhuzihou/dev/Genesis/.venv."

[[ -d "$WSL_LIB_DIR" ]] || fail "wsl-libdir-missing" \
  "Missing WSL shared library directory: $WSL_LIB_DIR" \
  "Next action: verify this machine is running WSL with GPU support."

if ! grep -qi microsoft /proc/version 2>/dev/null; then
  fail "not-wsl" \
    "This wrapper is intended for WSL/WSLg hosts." \
    "Next action: run the target script directly on non-WSL machines."
fi

if [[ -z "${DISPLAY:-}" && -z "${WAYLAND_DISPLAY:-}" ]]; then
  fail "no-display" \
    "Neither DISPLAY nor WAYLAND_DISPLAY is set." \
    "Next action: start this session from a WSLg-enabled shell."
fi

[[ -f "$SCRIPT_PATH" ]] || fail "target-script-not-found" \
  "Missing script: $SCRIPT_PATH"

SCRIPT_PATH="$(realpath "$SCRIPT_PATH")"

export LD_LIBRARY_PATH="$WSL_LIB_DIR${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
export PYOPENGL_PLATFORM="${PYOPENGL_PLATFORM:-glx}"
export PYTHONPATH="$REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}"

TARGET_GENESIS_FILE="$("$GENESIS_PYTHON" - "$SCRIPT_PATH" <<'PY' | tail -n 1
import os
import sys

script_path = os.path.abspath(sys.argv[1])
sys.path[0] = os.path.dirname(script_path)

import genesis

print(genesis.__file__)
PY
)"

[[ "$TARGET_GENESIS_FILE" == "$EXPECTED_GENESIS_INIT" ]] || fail "target-script-relies-on-nonlocal-genesis" \
  "Resolved genesis.__file__ in target execution context: $TARGET_GENESIS_FILE" \
  "Expected: $EXPECTED_GENESIS_INIT" \
  "Next action: remove the conflicting genesis package or script-local path shadowing."

echo "== WSLg Genesis Viewer Launch =="
echo "REPO_ROOT=$REPO_ROOT"
echo "GENESIS_PYTHON=$GENESIS_PYTHON"
echo "SCRIPT_PATH=$SCRIPT_PATH"
echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"
echo "PYTHONPATH=$PYTHONPATH"
echo "PYOPENGL_PLATFORM=$PYOPENGL_PLATFORM"
echo "LIBGL_ALWAYS_SOFTWARE=$LIBGL_ALWAYS_SOFTWARE"
echo "target_execution_genesis_file=$TARGET_GENESIS_FILE"
printf 'command=%q' "$GENESIS_PYTHON"
printf ' %q' "$SCRIPT_PATH" "$@"
printf '\n'

if [[ "$dry_run" == "1" ]]; then
  exit 0
fi

exec "$GENESIS_PYTHON" "$SCRIPT_PATH" "$@"
