"""
gusty.py — Random-gust wind profile using Gaussian perturbations.

Both speed and direction are perturbed independently with configurable
standard deviations.  Turbulence is scaled automatically based on gust size
relative to base speed.

Examples:
    # Moderate gusty day (6 m/s base, ±3 m/s gusts, ±20° direction shifts):
    python scripts/wind/gusty.py --speed 6 --dir 270 --gust-sigma 3 --dir-sigma 20

    # Light, erratic air:
    python scripts/wind/gusty.py --speed 2 --dir 180 --gust-sigma 1.5 --dir-sigma 40 --interval 3
"""
import sys, os, time, random, argparse
sys.path.insert(0, os.path.dirname(__file__))
from wind_base import WindBase


class GustyWind(WindBase):
    def __init__(self, base_speed, direction, gust_sigma, dir_sigma, interval, **kwargs):
        super().__init__(**kwargs)
        self.base_speed = base_speed
        self.direction = direction
        self.gust_sigma = gust_sigma
        self.dir_sigma = dir_sigma
        self.interval = interval

    def run(self) -> None:
        print(
            f"Gusty wind: base {self.base_speed:.1f} m/s  dir {self.direction:.0f}°\n"
            f"  speed σ={self.gust_sigma:.1f} m/s  dir σ={self.dir_sigma:.1f}°"
            f"  interval={self.interval:.1f}s\n"
            f"Press Ctrl+C to stop."
        )
        try:
            while True:
                speed = max(0.0, self.base_speed + random.gauss(0, self.gust_sigma))
                direction = self.direction + random.gauss(0, self.dir_sigma)
                turbulence = min(1.0, self.gust_sigma / max(1.0, self.base_speed))
                self.set_wind(speed, direction, turbulence)
                print(f"  {speed:5.1f} m/s  {direction % 360:5.0f}°  turb={turbulence:.2f}")
                time.sleep(self.interval)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    p = WindBase.base_parser("Gusty random wind for ArduPilot SITL")
    p.add_argument("--speed", type=float, default=6.0, help="Base wind speed m/s")
    p.add_argument("--dir", type=float, default=270.0, help="Mean wind direction degrees")
    p.add_argument("--gust-sigma", type=float, default=2.0, help="Speed std-dev m/s")
    p.add_argument("--dir-sigma", type=float, default=15.0, help="Direction std-dev degrees")
    p.add_argument("--interval", type=float, default=5.0, help="Update interval seconds")
    args = p.parse_args()
    GustyWind(args.speed, args.dir, args.gust_sigma, args.dir_sigma, args.interval,
              host=args.host, port=args.port).run()
