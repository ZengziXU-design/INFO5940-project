#!/bin/sh
set -eu
project_dir="$(CDPATH='' cd "$(dirname "$0")" && pwd)"
runtime="$HOME/Library/Application Support/CourseCompass/runtime/bin/python"
if [ ! -x "$runtime" ]; then
    runtime="python3"
fi
export PYTHONPATH="$project_dir/src"
exec "$runtime" -m coursecompass.agent.codespace "$@"
