#!/usr/bin/env bash
# reset_sim.sh — Force a clean SITL restart with EEPROM wipe.
#
# Restarts the sitl container with WIPE_EEPROM=true regardless of .env setting.
# Useful after editing boat_params.parm to ensure a clean parameter load.
#
# Usage:  ./scripts/reset_sim.sh
set -euo pipefail

cd "$(dirname "$0")/.."

echo "Restarting SITL with EEPROM wipe..."
WIPE_EEPROM=true docker compose restart sitl
echo "Done. Use 'docker compose logs -f sitl' to watch startup."
