#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
cd frontend
npm install --no-audit --no-fund
npm run build
cd ../backend
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed_integrations

python manage.py bootstrap_admin
