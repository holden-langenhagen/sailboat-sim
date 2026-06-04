"""
custom_template.py — Template for writing your own wind profiles.

Copy this file, rename it, and implement _compute_wind() with your own logic.
Everything else (connection, parameter updates, CLI) is handled by the base class.

Wind parameter reference:
    speed_ms:      Wind speed in m/s.  1 m/s ≈ 2 knots.
    direction_deg: Direction the wind is coming FROM (meteorological convention).
                   0 = North, 90 = East, 180 = South, 270 = West.
    turbulence:    0.0 = perfectly smooth laminar flow.
                   1.0 = severe turbulence (high-frequency rapid changes).
                   0.1–0.2 is realistic for open-water sailing.

Usage:
    python scripts/wind/custom_template.py
    python scripts/wind/custom_template.py --host sitl   (from inside Docker)
"""
import sys, os, time, argparse
sys.path.insert(0, os.path.dirname(__file__))
from wind_base import WindBase


class CustomWind(WindBase):

    def _compute_wind(self, elapsed_seconds: float):
        """
        Override this method with your own wind model.

        Args:
            elapsed_seconds: Time since run() was called.

        Returns:
            (speed_ms, direction_deg, turbulence)
        """
        # ── Example: rotating wind that completes one full 360° sweep in 5 minutes ──
        direction = (elapsed_seconds / 300.0) * 360.0   # 1 revolution / 5 min
        speed = 5.0
        turbulence = 0.1
        return speed, direction, turbulence

    def run(self) -> None:
        print("Running custom wind profile. Press Ctrl+C to stop.")
        t0 = time.time()
        try:
            while True:
                elapsed = time.time() - t0
                speed, direction, turbulence = self._compute_wind(elapsed)
                self.set_wind(speed, direction, turbulence)
                print(
                    f"  t={elapsed:6.0f}s  {speed:5.1f} m/s"
                    f"  {direction % 360:5.0f}°  turb={turbulence:.2f}"
                )
                time.sleep(1.0)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    p = WindBase.base_parser("Custom wind profile template for ArduPilot SITL")
    args = p.parse_args()
    CustomWind(host=args.host, port=args.port).run()
