#!/usr/bin/env bash
set -euo pipefail
unpack_dir=$(mktemp -d)
python -m zipfile -e carrerlyst-source.zip "$unpack_dir"
cp -a "$unpack_dir/backend" "$unpack_dir/frontend" "$unpack_dir/requirements.txt" .
bash "$unpack_dir/build.sh"
