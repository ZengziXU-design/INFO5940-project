#!/bin/sh
set -eu
cd "$(dirname "$0")"
local_tools="$HOME/Library/Application Support/CourseCompass"
if command -v uv >/dev/null 2>&1; then
    uv_bin="$(command -v uv)"
elif [ -x "$local_tools/tools/bin/uv" ]; then
    uv_bin="$local_tools/tools/bin/uv"
else
    echo "Install uv (see README), then open this launcher again."
    exit 1
fi
if [ -x "$local_tools/runtime/bin/python" ]; then
    export UV_PROJECT_ENVIRONMENT="$local_tools/runtime"
fi
exec "$uv_bin" run --locked python scripts/run_local.py "$@"
