"""
steady.py — Constant wind profile.

Sets SIM_WIND_SPD, SIM_WIND_DIR, and SIM_WIND_TURBULANCE once and refreshes
them every 60 s so they survive any ArduPilot parameter reset.

Examples:
    # 5 m/s westerly from the Windows host:
    python scripts/wind/steady.py --speed 5 --dir 270

    # 8 m/s south-westerly with some chop, connecting from inside Docker:
    python scripts/wind/steady.py --speed 8 --dir 225 --turbulence 0.25 --host sitl
"""
import sys
import time
import os
sys.path.insert(0, os.path.dirname(__file__))

import argparse
from wind_base import WindBase


class SteadyWind(WindBase):
    def __init__(self, speed: float, direction: float, turbulence: float, **kwargs):
        super().__init__(**kwargs)
        self.speed = speed
        self.direction = direction
        self.turbulence = turbulence

    def run(self) -> None:
        print(
            f"Steady wind: {self.speed:.1f} m/s  from {self.direction:.0f}°"
            f"  turbulence={self.turbulence:.2f}"
        )
        print("Press Ctrl+C to stop.")
        try:
            while True:
                self.set_wind(self.speed, self.direction, self.turbulence)
                time.sleep(60)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    p = WindBase.base_parser("Set a constant wind in ArduPilot SITL")
    p.add_argument("--speed", type=float, default=5.0, help="Wind speed m/s")
    p.add_argument("--dir", type=float, default=270.0, help="Wind direction degrees (0=N)")
    p.add_argument("--turbulence", type=float, default=0.10, help="Turbulence 0–1")
    args = p.parse_args()
    SteadyWind(args.speed, args.dir, args.turbulence, host=args.host, port=args.port).run()
