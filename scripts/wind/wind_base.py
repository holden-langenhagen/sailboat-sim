"""
wind_base.py — Shared MAVLink connection and parameter-set helpers for wind scripts.

All wind scripts inherit WindBase.  Connect to the SITL via:
    python steady.py --host 127.0.0.1 --port 14550   (from host)
    python steady.py --host sitl --port 14550          (from inside Docker)
"""
import time
import argparse
from pymavlink import mavutil


class WindBase:
    """Connect to ArduPilot SITL and expose set_wind() via MAVLink PARAM_SET."""

    def __init__(self, host: str = "127.0.0.1", port: int = 14550):
        url = f"udpout:{host}:{port}"
        print(f"Connecting to {url} ...")
        self.conn = mavutil.mavlink_connection(url)

        # Send a GCS heartbeat immediately so MAVProxy's udpin listener
        # registers this endpoint and begins forwarding MAVLink back to us.
        self.conn.mav.heartbeat_send(
            mavutil.mavlink.MAV_TYPE_GCS,
            mavutil.mavlink.MAV_AUTOPILOT_INVALID,
            0, 0, 0,
        )

        # Wait for the autopilot heartbeat (skip GCS-type heartbeats from
        # MAVProxy).  Newer pymavlink does not write back to conn.target_system
        # from wait_heartbeat(), so we extract and set it manually.
        deadline = time.time() + 15
        while True:
            remaining = max(0.1, deadline - time.time())
            msg = self.conn.recv_match(type="HEARTBEAT", blocking=True, timeout=remaining)
            if msg is None:
                raise RuntimeError(f"No autopilot heartbeat from {url} (timeout)")
            if msg.type == mavutil.mavlink.MAV_TYPE_GCS:
                continue
            self.conn.target_system = msg.get_srcSystem()
            self.conn.target_component = msg.get_srcComponent()
            break

        print(
            f"Connected — system {self.conn.target_system}, "
            f"component {self.conn.target_component}"
        )

    def set_param(self, name: str, value: float) -> None:
        """Send a PARAM_SET message and give the FC a moment to apply it."""
        self.conn.mav.param_set_send(
            self.conn.target_system,
            self.conn.target_component,
            name.encode("utf-8"),
            float(value),
            mavutil.mavlink.MAV_PARAM_TYPE_REAL32,
        )
        time.sleep(0.08)

    def set_wind(self, speed_ms: float, direction_deg: float, turbulence: float = 0.1) -> None:
        """
        Update all three SITL wind parameters atomically.

        Args:
            speed_ms:      Wind speed in m/s (0+).
            direction_deg: Direction the wind is coming FROM, degrees (0=N, 270=W).
            turbulence:    Turbulence intensity, 0.0 (smooth) to 1.0 (very gusty).
        """
        speed_ms = max(0.0, speed_ms)
        turbulence = max(0.0, min(1.0, turbulence))
        self.set_param("SIM_WIND_SPD", speed_ms)
        self.set_param("SIM_WIND_DIR", direction_deg % 360)
        self.set_param("SIM_WIND_TURBULANCE", turbulence)

    def run(self) -> None:
        raise NotImplementedError

    @staticmethod
    def base_parser(description: str) -> argparse.ArgumentParser:
        """Return an ArgumentParser pre-loaded with --host / --port."""
        p = argparse.ArgumentParser(description=description)
        p.add_argument("--host", default="127.0.0.1",
                       help="MAVLink host (default: 127.0.0.1 for host machine)")
        p.add_argument("--port", type=int, default=14550,
                       help="MAVLink UDP port (default: 14550)")
        return p
