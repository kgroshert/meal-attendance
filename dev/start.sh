#!/bin/bash
# Start a local Home Assistant on http://127.0.0.1:8124 that uses this checkout.
# Its data is in dev/config, which is not part of the repo. Delete it to start over.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/hass ]; then
  uv venv -p 3.14 .venv
  uv pip install -p .venv homeassistant==2026.12.3 home-assistant-frontend==20261125.7
fi

mkdir -p config/custom_components
ln -sfn "$PWD/../custom_components/meal_attendance" config/custom_components/meal_attendance
if [ ! -f config/configuration.yaml ]; then
  cat > config/configuration.yaml <<'YAML'
homeassistant:
  time_zone: Europe/Berlin
http:
  server_host: 127.0.0.1
  server_port: 8124
frontend:
config:
person:
# Installs packages that the page for adding integrations needs
assist_pipeline:
logger:
  default: warning
YAML
fi
exec .venv/bin/hass -c config
