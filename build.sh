#!/usr/bin/env bash
set -euo pipefail
python -m zipfile -e carrerlyst-source.zip .
bash build.sh
