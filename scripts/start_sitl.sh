#!/usr/bin/env bash
# start_sitl.sh — Runs ArduRover SITL + MAVProxy as paired Docker processes.
# Bypasses sim_vehicle.py for reliable headless operation.
set -uo pipefail

LAT="${SIM_HOME_LAT:-43.5}"
LON="${SIM_HOME_LON:--68.5}"
ALT="${SIM_HOME_ALT:-0}"
HDG="${SIM_HOME_HDG:-0}"
WIPE="${WIPE_EEPROM:-true}"
GCS_PORT="${MAVLINK_GCS_PORT:-14550}"

export PATH="/root/.local/bin:${PATH}"

echo "════════════════════════════════════"
echo " ArduPilot Sailboat SITL"
echo " Home : ${LAT}, ${LON}"
echo " Alt  : ${ALT} m   Hdg: ${HDG}°"
echo " Wipe EEPROM : ${WIPE}"
echo "════════════════════════════════════"

WIPE_FLAG=""
if [ "${WIPE}" = "true" ]; then
    WIPE_FLAG="-w"
fi

# Build defaults list. sailboat.parm ships with ArduPilot and contains
# sail-physics parameters (sail area, drag coefficients, etc.) that
# sim_vehicle.py would normally auto-include for --model=sailboat but
# we must add explicitly when launching ardurover directly.
DEFAULTS="/ardupilot/Tools/autotest/default_params/rover.parm"
if [ -f "/ardupilot/Tools/autotest/default_params/sailboat.parm" ]; then
    echo "Loading sailboat SITL defaults."
    DEFAULTS="${DEFAULTS},/ardupilot/Tools/autotest/default_params/sailboat.parm"
fi
DEFAULTS="${DEFAULTS},/config/boat_params.parm,/config/sitl_defaults.parm,/config/physics_tuning.parm"

# ── Start ardurover SITL in background ────────────────────────────────────────
/ardupilot/build/sitl/bin/ardurover \
    -S \
    ${WIPE_FLAG} \
    --model=sailboat \
    --speedup=1 \
    --home="${LAT},${LON},${ALT},${HDG}" \
    --defaults="${DEFAULTS}" \
    --sim-address=127.0.0.1 \
    -I0 &>/tmp/ardurover.log &
ROVER_PID=$!

tail -f /tmp/ardurover.log &

# Quick sanity check: did ardurover actually start?
sleep 1
if ! kill -0 "${ROVER_PID}" 2>/dev/null; then
    echo "ERROR: ardurover failed to start. Log:" >&2
    cat /tmp/ardurover.log >&2
    exit 1
fi

# Wait for ardurover's MAVLink TCP port (5760) to open
echo "Waiting for ardurover on tcp:127.0.0.1:5760 ..."
READY=0
for i in $(seq 1 30); do
    if python3 -c "import socket; s=socket.socket(); s.settimeout(1); s.connect(('127.0.0.1',5760)); s.close()" 2>/dev/null; then
        READY=1
        break
    fi
    sleep 1
done
if [ "${READY}" -eq 0 ]; then
    echo "ERROR: timed out waiting for ardurover TCP port" >&2
    cat /tmp/ardurover.log >&2
    exit 1
fi
echo "ardurover is ready."

# ── Watchdog: if ardurover dies, kill MAVProxy so Docker restarts the container ─
# We save $$ here because after `exec` below this shell IS MAVProxy (same PID).
SELF_PID=$$
( while kill -0 "${ROVER_PID}" 2>/dev/null; do sleep 2; done
  echo "ardurover exited — stopping MAVProxy" >&2
  kill "${SELF_PID}" 2>/dev/null || true ) &

# ── Run MAVProxy as the foreground process ────────────────────────────────────
# `exec` replaces this shell with MAVProxy so it inherits the container's
# stdin/TTY (kept open by tty:true in docker-compose), which prevents MAVProxy
# from exiting on EOF.
exec mavproxy.py \
    --master=tcp:127.0.0.1:5760 \
    --sitl=127.0.0.1:5501 \
    --out=udpout:host.docker.internal:"${GCS_PORT}" \
    --out=udpin:0.0.0.0:14550 \
    --out=udpout:ros2:14551
