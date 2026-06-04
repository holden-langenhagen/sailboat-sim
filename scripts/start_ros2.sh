#!/usr/bin/env bash
# start_ros2.sh — Container entrypoint for the ROS2 / MAVROS container.
#
# Starts MAVROS as the primary process so docker-compose log/signal handling
# works correctly. Users enter the container with:
#   docker exec -it sailboat-ros2 bash
set -eo pipefail

# ROS2 setup scripts reference optional variables (e.g. AMENT_TRACE_SETUP_FILES)
# that are unset in a clean Docker environment. Disable nounset around sourcing.
set +u
source /opt/ros/humble/setup.bash
if [ -f /ros2_ws/install/setup.bash ]; then
    source /ros2_ws/install/setup.bash
fi
set -u

FCU_URL="${MAVROS_FCU_URL:-udp://:14551@}"

echo "════════════════════════════════════"
echo " MAVROS bridge"
echo " FCU URL : ${FCU_URL}"
echo "════════════════════════════════════"

# Try apm.launch first (ROS2 Humble apt package uses XML launch files).
# Fall back to apm.launch.py if the XML variant is not present.
LAUNCH_PKG_DIR=$(ros2 pkg prefix mavros 2>/dev/null)/share/mavros/launch

if [ -f "${LAUNCH_PKG_DIR}/apm.launch" ]; then
    LAUNCH_FILE="apm.launch"
elif [ -f "${LAUNCH_PKG_DIR}/apm.launch.py" ]; then
    LAUNCH_FILE="apm.launch.py"
else
    echo "ERROR: cannot find mavros apm launch file in ${LAUNCH_PKG_DIR}" >&2
    exit 1
fi

# Start Foxglove WebSocket bridge in background (port 8765).
# Provides live ROS2 topic streaming to Foxglove Studio for map visualisation.
ros2 launch foxglove_bridge foxglove_bridge_launch.xml \
    port:=8765 2>&1 | sed 's/^/[foxglove] /' &

exec ros2 launch mavros "${LAUNCH_FILE}" \
    fcu_url:="${FCU_URL}" \
    tgt_system:=1 \
    tgt_component:=1
