# ArduPilot Sailboat SITL — Docker Simulation Environment

A self-contained Docker environment for simulating an autonomous sailboat with ArduPilot SITL. Run the simulation, connect [Mission Planner](https://ardupilot.org/planner/), visualize in [Foxglove Studio](https://studio.foxglove.dev), inject custom wind, and write ROS 2 path-planning nodes — all from Windows with no native Linux installation required.

---

## Prerequisites

Install **Docker Desktop** before anything else:

- [Download for Windows](https://www.docker.com/products/docker-desktop/) — enable the **WSL 2 backend** in Settings → General

Optional (for connecting Mission Planner):
- [Mission Planner](https://ardupilot.org/planner/docs/mission-planner-installation.html) — free download

> **Note:** pymavlink and all other dependencies are pre-installed inside the Docker containers. You do not need to install anything else on your Windows machine.

---

## 1. Build

Open a **PowerShell** terminal in the repository folder and run:

```powershell
docker compose build
```

> **Build time: 25–40 minutes** the first time — ArduPilot compiles from source inside the image.  
> Subsequent `docker compose up` starts in ~10 seconds with no rebuild needed.

---

## 2. Start the Simulation

```powershell
docker compose up
```

You should see two streams of log output:

- `sitl` — ArduPilot SITL startup text, then MAVProxy routing messages
- `ros2` — MAVROS heartbeat messages once the SITL is ready (~30 s)

Leave this terminal running. Open additional terminals for the steps below.

---

## 3. Connect Mission Planner

1. Launch **Mission Planner** on your Windows machine.
2. In the top-right connection dropdown, select **UDP**.
3. Click **Connect**.
4. In the port dialog enter **14550** (leave the host/IP field blank).
5. Click **OK**.

The map should center on **Lake Mascoma, NH** and show the sailboat icon.

> If the connection times out, see [Troubleshooting](#troubleshooting).

---

## 4. Visualize in Foxglove Studio

[Foxglove Studio](https://studio.foxglove.dev) is a free browser-based visualizer for ROS 2. It starts automatically inside the simulation — no installation needed.

1. Open **[https://studio.foxglove.dev](https://studio.foxglove.dev)** in your browser.
2. Click **Open connection → Foxglove WebSocket**.
3. Enter `ws://localhost:8765` and click **Open**.
4. Click the layout icon (top-left) → **Import from file** → select `foxglovelayout.json` from this folder.

You should see a map panel with the boat's GPS position and a breadcrumb trail.

**Useful topics to add as panels:**

| Panel | Topic | What you see |
|-------|-------|-------------|
| Map | `/mavros/global_position/global` | Live GPS position + trail |
| Map | `/sailboat/target` | History of commanded waypoints |
| Plot | `/mavros/wind_estimation` | Wind speed and direction |
| Raw Messages | `/mavros/state` | Armed / mode status |

---

## 5. Run a Wind Script

Wind scripts set the simulated wind speed and direction in real time. Open a **new PowerShell terminal** and enter the SITL container:

```powershell
docker exec -it sailboat-sitl bash
```

Inside the container, run any of the scripts under `/wind_scripts/`:

```bash
# Steady 6 m/s westerly
python3 /wind_scripts/steady.py --speed 6 --dir 270

# Gusty south-westerly
python3 /wind_scripts/gusty.py --speed 7 --dir 225 --gust-sigma 3 --dir-sigma 20

# Sinusoidal direction shift
python3 /wind_scripts/sinusoidal.py --speed 5 --dir 270 --dir-amp 30 --period 120
```

Wind changes appear immediately in Mission Planner's wind display. Press **Ctrl+C** to stop the script (wind holds at its last value).

---

## 6. Run the Example Planner Node

The example planner arms the boat, switches to GUIDED mode, and sails to a waypoint 300 m south of the home position.

Open a **new PowerShell terminal** and enter the ROS 2 container:

```powershell
docker exec -it sailboat-ros2 bash
```

Inside the container, build and run the workspace:

```bash
cd /ros2_ws
colcon build --symlink-install
source install/setup.bash
ros2 run sailboat_planning example_planner
```

You should see the boat arm, switch modes, and begin moving toward the waypoint. The waypoint trail appears in Foxglove. Press **Ctrl+C** to stop — the node will disarm the boat automatically.

> The `ros2_ws/` folder is volume-mounted from your Windows machine. You can edit `.py` files in VS Code and re-run without rebuilding (thanks to `--symlink-install`).

---

## 7. Stop or Reset

**Stop the simulation:**

```powershell
docker compose down        # stop and remove containers
docker compose stop        # pause without removing
```

**Reset — wipe EEPROM and reload all parameters from `.parm` files:**

```powershell
$env:WIPE_EEPROM="true"; docker compose restart sitl; Remove-Item env:WIPE_EEPROM
```

**Move the home position:** edit `SIM_HOME_LAT` / `SIM_HOME_LON` in `.env`, then restart.

---

---

## Development Reference

### Tuning Boat Parameters

Parameters are loaded from files in `config/` on every restart (EEPROM is wiped by default):

| File | Purpose |
|------|---------|
| `config/boat_params.parm` | Sailboat geometry, sail controller, rudder PID |
| `config/sitl_defaults.parm` | Starting wind, GPS/IMU sensor noise |
| `config/physics_tuning.parm` | Waves, tidal current, wind scaling — with full inline documentation |

Edit on Windows in VS Code, then restart the SITL container to apply:

```powershell
docker compose restart sitl
```

Key parameters to tune:

| Parameter | What it controls |
|-----------|-----------------|
| `SAIL_NO_GO_ANGLE` | Half-width of the no-go zone (degrees) |
| `SAIL_ANGLE_IDEAL` | Sail angle of attack for maximum drive |
| `SAIL_XTRACK_MAX` | Cross-track error that triggers a tack (metres) |
| `WP_RADIUS` | Waypoint acceptance circle radius (metres) |
| `ATC_STR_RAT_P/I/D` | Rudder heading PID gains |

> Parameters changed live via Mission Planner (Config → Full Parameter List → Write Params) are stored in the container's EEPROM only and are lost on restart. Copy tuned values back into `config/boat_params.parm` to make them permanent.

### Writing a Custom Wind Profile

Copy `scripts/wind/custom_template.py` (it lives at `/wind_scripts/custom_template.py` inside the container) and override `_compute_wind()`:

```python
def _compute_wind(self, elapsed_seconds: float):
    speed = 5.0 + 2.0 * my_weather_model(elapsed_seconds)
    direction = 270.0
    turbulence = 0.15
    return speed, direction, turbulence
```

Run it from inside the SITL container:

```bash
docker exec -it sailboat-sitl bash
python3 /wind_scripts/my_custom_wind.py --speed 5 --dir 270
```

### Adding a New ROS 2 Package

```bash
# Inside the ros2 container
cd /ros2_ws/src
ros2 pkg create my_algorithm \
    --build-type ament_python \
    --dependencies rclpy mavros_msgs sensor_msgs geographic_msgs

cd /ros2_ws
colcon build --packages-select my_algorithm --symlink-install
```

### Changing Hardcoded Physics Constants

Mass, sail area, and turning circle are compiled into the ArduPilot SITL binary. See `config/physics_tuning.parm` (Section 0) for the exact values, file locations, and `sed` patch examples. Changing them requires editing `Dockerfile.sitl` and rebuilding:

```powershell
docker compose build sitl   # ~25–40 min first time
docker compose up
```

### Rebuilding Individual Images

```powershell
docker compose build sitl   # rebuild only the SITL image
docker compose build ros2   # rebuild only the ROS 2 image
```

---

## Architecture

```
Windows host
  ├─ Mission Planner ─────── UDP 14550 ◄── MAVProxy udpout (push to host)
  ├─ Wind scripts ─────────── UDP 14552 → Docker port → MAVProxy udpin
  └─ Foxglove Studio ──────── WS  8765  ◄── foxglove_bridge (in ros2 container)

                    ┌──────────────────────────────┐
                    │  sitl container               │
                    │  ArduPilot Rover 4.5 SITL     │
                    │  (sailboat model)             │
                    │  MAVProxy                     │
                    │    ├─ udpout→host:14550  ──────────► Mission Planner
                    │    ├─ udpin:0.0.0.0:14550 ◄─────── Wind scripts (14552)
                    │    └─ udpout→ros2:14551   ──────► MAVROS
                    └──────────────────────────────┘
                               │ sailnet (Docker bridge)
                    ┌──────────────────────────────┐
                    │  ros2 container               │
                    │  ROS 2 Humble + MAVROS        │
                    │  foxglove_bridge :8765 ─────────────► Foxglove Studio
                    │  ros2_ws/ (volume-mounted)    │
                    └──────────────────────────────┘
```

Two Docker containers share a private Docker network (`sailnet`):

| Container | Role |
|-----------|------|
| `sailboat-sitl` | ArduPilot Rover SITL + sailboat physics model + MAVProxy router |
| `sailboat-ros2` | ROS 2 Humble + MAVROS bridge + Foxglove bridge + your planning workspace |

**Key design decisions:**
- `sim_vehicle.py` is bypassed — `ardurover` runs directly so the container doesn't exit when stdin closes.
- MAVProxy uses `udpout` (push) to Mission Planner so there is no Docker port binding conflict.
- `sailboat.parm` (ArduPilot's built-in sail physics defaults) is explicitly included in the defaults chain — without it the boat does not respond to wind.
- `WIPE_EEPROM=true` by default so parameters always reload from `.parm` files on restart.

---

## Project Layout

```
sailboat-sim/
├── docker-compose.yml          — Service definitions and port mappings
├── .env                        — Home position, ports, ArduPilot branch tag
├── Dockerfile.sitl             — ArduPilot SITL image (Ubuntu 22.04 + waf build)
├── Dockerfile.ros2             — ROS 2 Humble + MAVROS + foxglove_bridge image
├── foxglovelayout.json         — Foxglove Studio saved layout
│
├── config/
│   ├── boat_params.parm        — Sailboat parameters (edit for your boat)
│   ├── sitl_defaults.parm      — SITL sensor noise + starting wind
│   └── physics_tuning.parm     — Waves, tide, wind scaling + hardcoded-constant docs
│
├── scripts/
│   ├── start_sitl.sh           — SITL container entrypoint
│   ├── start_ros2.sh           — ROS 2 container entrypoint
│   ├── reset_sim.sh            — Force EEPROM wipe + restart
│   └── wind/
│       ├── wind_base.py        — pymavlink base class (shared by all scripts)
│       ├── steady.py           — Constant wind
│       ├── gusty.py            — Random Gaussian gusts
│       ├── sinusoidal.py       — Sinusoidal speed/direction variation
│       └── custom_template.py  — Template for custom profiles
│
└── ros2_ws/                    — Volume-mounted ROS 2 workspace
    └── src/
        └── sailboat_planning/  — Example package (copy and extend)
            ├── package.xml
            ├── setup.py
            ├── setup.cfg
            ├── resource/sailboat_planning
            └── sailboat_planning/
                ├── __init__.py
                └── example_planner_node.py
```

---

## Troubleshooting

### Mission Planner says "No Heartbeat Packets Received"

1. Confirm the `sitl` container is running:
   ```powershell
   docker compose ps
   docker compose logs sitl
   ```
2. Allow inbound UDP 14550 through Windows Firewall (run PowerShell as Administrator):
   ```powershell
   netsh advfirewall firewall add rule name="ArduPilot SITL" protocol=UDP dir=in localport=14550 action=allow
   ```
3. In Mission Planner verify: **UDP** connection, host blank or `0.0.0.0`, port **14550**.

### MAVROS shows "No heartbeat from FCU"

The ROS 2 container starts before the SITL binary finishes booting (~30 s). Wait a minute, then check: `docker compose logs -f ros2`. MAVROS reconnects automatically once SITL is ready.

### Wind script says "Connection timed out"

- Confirm the `sitl` container is running: `docker compose ps`
- Run the script from inside the SITL container (not from Windows):
  ```powershell
  docker exec -it sailboat-sitl bash
  python3 /wind_scripts/steady.py --speed 6 --dir 270
  ```

### `ros2 run` reports "No executable found"

The workspace needs to be built inside the container:
```bash
docker exec -it sailboat-ros2 bash
cd /ros2_ws
rm -rf build/ install/ log/   # clear stale artifacts if present
colcon build --symlink-install
source install/setup.bash
ros2 run sailboat_planning example_planner
```

### `colcon build` fails with a missing package

```bash
apt-get install -y ros-humble-<package-name>
colcon build --symlink-install
```

### Docker build fails at the waf step

Usually a network issue during package download. Retry with:
```powershell
docker compose build --no-cache sitl
```

### Change the ArduPilot version

Edit `ARDUPILOT_TAG` in `.env` then rebuild:
```powershell
docker compose build sitl
```
Valid values: `Rover-4.5` (default), `Rover-4.4`, `Rover-4.3`, `master`, or a specific tag like `ArduRover-4.5.7`.

---

*Built with [Claude Code](https://claude.ai/code)*
