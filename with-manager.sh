#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
set -eu
base=$(dirname "$(realpath "$0")")
python=python3
if [ -x "$base/.venv/bin/python" ]; then python="$base/.venv/bin/python"; fi
exec "$python" "$base/manager.py" "$@"
