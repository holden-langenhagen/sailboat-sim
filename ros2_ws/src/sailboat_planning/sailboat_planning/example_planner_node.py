#!/usr/bin/env python3
"""
example_planner_node.py — Skeleton path-planning node for ArduPilot sailboat SITL.

Demonstrates:
  - Subscribing to GPS position, wind estimate, and vehicle state via MAVROS
  - Switching to GUIDED mode, then arming (separate steps — arm after mode confirms)
  - Publishing a target waypoint via /mavros/setpoint_position/global
  - Disarming cleanly on Ctrl+C

Replace the body of _run_planner() with your own path-planning logic.

Build and run:
    docker exec -it sailboat-ros2 bash
    cd /ros2_ws && colcon build --symlink-install
    source install/setup.bash
    ros2 run sailboat_planning example_planner

Key MAVROS topics:
    /mavros/state                  (mavros_msgs/State)             — armed, mode, connected
    /mavros/global_position/global (sensor_msgs/NavSatFix)         — GPS lat/lon/alt
    /mavros/wind_estimation        (geometry_msgs/TwistWithCovarianceStamped) — wind vector
    /mavros/setpoint_position/global (geographic_msgs/GeoPoseStamped) — send target
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from rclpy.signals import SignalHandlerOptions

from sensor_msgs.msg import NavSatFix
from geometry_msgs.msg import TwistWithCovarianceStamped
from mavros_msgs.msg import State
from mavros_msgs.srv import CommandBool, SetMode
from geographic_msgs.msg import GeoPoseStamped


_SENSOR_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    history=HistoryPolicy.KEEP_LAST,
    durability=DurabilityPolicy.VOLATILE,
    depth=10,
)


class SailboatPlannerNode(Node):
    """
    Minimal path-planner skeleton.

    State machine each tick:
      1. If mode != GUIDED  → request GUIDED, wait for confirmation
      2. If not armed       → request arm,    wait for confirmation
      3. Armed + GUIDED     → call _run_planner() and send waypoint
    """

    def __init__(self):
        super().__init__("sailboat_planner")

        self.vehicle_state: State | None = None
        self.position: NavSatFix | None = None
        self.wind: TwistWithCovarianceStamped | None = None

        self.create_subscription(State, "/mavros/state",
                                 self._on_state, 10)
        self.create_subscription(NavSatFix, "/mavros/global_position/global",
                                 self._on_position, _SENSOR_QOS)
        self.create_subscription(TwistWithCovarianceStamped, "/mavros/wind_estimation",
                                 self._on_wind, _SENSOR_QOS)

        self.wp_pub = self.create_publisher(
            GeoPoseStamped, "/mavros/setpoint_position/global", 10
        )
        # Publishes the current target as NavSatFix so Foxglove's Map panel
        # can display it as a second layer alongside the GPS track.
        self.target_pub = self.create_publisher(
            NavSatFix, "/sailboat/target", 10
        )

        self._arm_client = self.create_client(CommandBool, "/mavros/cmd/arming")
        self._mode_client = self.create_client(SetMode, "/mavros/set_mode")

        self.create_timer(2.0, self._planning_tick)
        self.get_logger().info("Sailboat planner node started. Waiting for MAVROS...")

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def _on_state(self, msg: State) -> None:
        prev = self.vehicle_state
        self.vehicle_state = msg
        if (prev is None or not prev.connected) and msg.connected:
            self.get_logger().info("MAVROS connected to SITL.")
        if prev is not None and prev.mode != msg.mode:
            self.get_logger().info(f"Mode → {msg.mode}")
        if prev is not None and prev.armed != msg.armed:
            self.get_logger().info("Vehicle armed." if msg.armed else "Vehicle disarmed.")

    def _on_position(self, msg: NavSatFix) -> None:
        self.position = msg

    def _on_wind(self, msg: TwistWithCovarianceStamped) -> None:
        self.wind = msg

    # ── Planning tick ─────────────────────────────────────────────────────────

    def _planning_tick(self) -> None:
        if self.vehicle_state is None or not self.vehicle_state.connected:
            return
        if self.position is None:
            self.get_logger().info("Waiting for GPS fix...", throttle_duration_sec=10.0)
            return

        lat = self.position.latitude
        lon = self.position.longitude
        self.get_logger().info(
            f"Position: {lat:.5f}°N  {lon:.5f}°E",
            throttle_duration_sec=5.0,
        )

        if self.wind is not None:
            wx = self.wind.twist.twist.linear.x
            wy = self.wind.twist.twist.linear.y
            spd = math.hypot(wx, wy)
            direction = math.degrees(math.atan2(-wx, -wy)) % 360
            self.get_logger().info(
                f"Wind: {spd:.1f} m/s from {direction:.0f}°",
                throttle_duration_sec=5.0,
            )

        state = self.vehicle_state

        # Step 1: ensure GUIDED mode — wait for confirmation before arming.
        if state.mode != "GUIDED":
            self.get_logger().info("Requesting GUIDED mode...",
                                   throttle_duration_sec=5.0)
            if self._mode_client.service_is_ready():
                req = SetMode.Request()
                req.custom_mode = "GUIDED"
                self._mode_client.call_async(req)
            return

        # Step 2: arm — only after GUIDED is confirmed.
        if not state.armed:
            self.get_logger().info("Requesting arm...", throttle_duration_sec=5.0)
            if self._arm_client.service_is_ready():
                req = CommandBool.Request()
                req.value = True
                self._arm_client.call_async(req)
            return

        # Step 3: armed + GUIDED → run planner.
        self._run_planner(lat, lon)

    # ── Override this with your algorithm ─────────────────────────────────────

    def _run_planner(self, current_lat: float, current_lon: float) -> None:
        """
        Insert your path-planning algorithm here.

        Helpers available:
            self.send_waypoint(lat, lon)  — command autopilot to a global position
            self.vehicle_state            — current mode / armed status
            self.wind                     — latest wind twist message
        """
        # Demo: ~300 m due south of start.
        # 1° latitude ≈ 111 km, so 300 m ≈ 0.0027°.
        target_lat = current_lat - 0.0027
        target_lon = current_lon

        self.get_logger().info(
            f"Target: {target_lat:.5f}°N  {target_lon:.5f}°E",
            throttle_duration_sec=10.0,
        )
        self.send_waypoint(target_lat, target_lon)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def send_waypoint(self, lat: float, lon: float, alt: float = 0.0) -> None:
        """Publish a global setpoint; autopilot must be armed in GUIDED mode."""
        stamp = self.get_clock().now().to_msg()

        wp = GeoPoseStamped()
        wp.header.stamp = stamp
        wp.header.frame_id = "map"
        wp.pose.position.latitude = lat
        wp.pose.position.longitude = lon
        wp.pose.position.altitude = alt
        self.wp_pub.publish(wp)

        # Mirror the target as NavSatFix for Foxglove map visualisation.
        fix = NavSatFix()
        fix.header.stamp = stamp
        fix.header.frame_id = "map"
        fix.latitude = lat
        fix.longitude = lon
        fix.altitude = alt
        self.target_pub.publish(fix)

    def disarm(self) -> None:
        """Best-effort disarm. Call before shutdown."""
        if self._arm_client.service_is_ready():
            req = CommandBool.Request()
            req.value = False
            self._arm_client.call_async(req)
            self.get_logger().info("Disarm requested.")


# ── Entry point ────────────────────────────────────────────────────────────────

def main(args=None):
    # Disable rclpy's built-in SIGINT handler.  The default handler calls
    # context.try_shutdown() *before* raising KeyboardInterrupt, leaving the
    # context invalid by the time our cleanup code runs.  With NO handlers,
    # Python raises KeyboardInterrupt normally and the context stays alive
    # until we explicitly shut it down below.
    rclpy.init(args=args, signal_handler_options=SignalHandlerOptions.NO)
    node = SailboatPlannerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    # Context is still valid here — safe to disarm.
    node.get_logger().info("Shutting down — disarming...")
    node.disarm()
    # Spin briefly so the async disarm request is actually sent before teardown.
    for _ in range(10):
        try:
            rclpy.spin_once(node, timeout_sec=0.1)
        except Exception:
            break

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
