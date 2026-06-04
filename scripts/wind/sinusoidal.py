"""
sinusoidal.py — Sinusoidal wind: speed and/or direction oscillate over a period.

Useful for testing tack/jibe decision-making when the wind shifts predictably,
e.g. simulating a sea-breeze oscillation or a long swell-driven pattern.

Examples:
    # Wind shifts ±30° over a 2-minute period, speed held constant:
    python scripts/wind/sinusoidal.py --speed 5 --dir 270 --dir-amp 30 --period 120

    # Speed pulses between 3 and 9 m/s every 45 seconds:
    python scripts/wind/sinusoidal.py --speed 6 --speed-amp 3 --period 45

    # Combined speed and direction oscillation (phase-offset):
    python scripts/wind/sinusoidal.py --speed 5 --dir 270 --speed-amp 2 --dir-amp 25 --period 90
"""
import sys, os, time, math, argparse
sys.path.insert(0, os.path.dirname(__file__))
from wind_base import WindBase


class SinusoidalWind(WindBase):
    def __init__(self, base_speed, base_dir, speed_amp, dir_amp, period, **kwargs):
        super().__init__(**kwargs)
        self.base_speed = base_speed
        self.base_dir = base_dir
        self.speed_amp = speed_amp
        self.dir_amp = dir_amp
        self.period = period

    def run(self) -> None:
        print(
            f"Sinusoidal wind: {self.base_speed:.1f}±{self.speed_amp:.1f} m/s"
            f"  {self.base_dir:.0f}°±{self.dir_amp:.0f}°"
            f"  period={self.period:.0f}s\nPress Ctrl+C to stop."
        )
        t0 = time.time()
        try:
            while True:
                t = time.time() - t0
                phase = 2 * math.pi * t / self.period
                speed = self.base_speed + self.speed_amp * math.sin(phase)
                direction = self.base_dir + self.dir_amp * math.sin(phase + math.pi / 4)
                speed = max(0.0, speed)
                self.set_wind(speed, direction, turbulence=0.05)
                print(
                    f"  t={t:6.0f}s  {speed:5.1f} m/s"
                    f"  {direction % 360:5.0f}°"
                )
                time.sleep(1.0)
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    p = WindBase.base_parser("Sinusoidal wind profile for ArduPilot SITL")
    p.add_argument("--speed", type=float, default=5.0, help="Base speed m/s")
    p.add_argument("--dir", type=float, default=270.0, help="Base direction degrees")
    p.add_argument("--speed-amp", type=float, default=0.0, help="Speed amplitude m/s")
    p.add_argument("--dir-amp", type=float, default=30.0, help="Direction amplitude degrees")
    p.add_argument("--period", type=float, default=60.0, help="Period seconds")
    args = p.parse_args()
    SinusoidalWind(args.speed, args.dir, args.speed_amp, args.dir_amp, args.period,
                   host=args.host, port=args.port).run()
