# ArduPilot Sailboat SITL — Docker Simulation Environment

A self-contained Docker environment for simulating a sailboat with ArduPilot SITL.
Connect Mission Planner from your Windows host, write ROS2 path-planning nodes,
tune real-boat parameters, and run custom wind scripts.

---

## Contents

- [Architecture](#architecture)
- [Prerequisites](#prerequisites)
- [First-time build](#first-time-build)
- [Starting the simulation](#starting-the-simulation)
- [Connecting Mission Planner](#connecting-mission-planner)
- [Visualising with Foxglove Studio](#visualising-with-foxglove-studio)
- [Running wind scripts](#running-wind-scripts)
- [ROS2 development](#ros2-development)
- [Tuning boat parameters](#tuning-boat-parameters)
- [Resetting the simulation](#resetting-the-simulation)
- [Stopping the simulation](#stopping-the-simulation)
- [Project layout](#project-layout)
- [Troubleshooting](#troubleshooting)

---

## Architecture

```
Windows host
  └─ Mission Planner ── UDP 14550 ──► Docker port 14550
                                           │
                             ┌─────────────┴──────────────┐
                             │   sitl container            │
                             │   ArduPilot Rover SITL      │
                             │   (sailboat model)          │
                             │   MAVProxy                  │
                             │     ├─ udpin:0.0.0.0:14550  │  ◄── Mission Planner
                             │     └─ udpout:ros2:14551    │  ──► MAVROS
                             └─────────────────────────────┘
                                           │ Docker sailnet
                             ┌─────────────┴──────────────┐
                             │   ros2 container            │
                             │   ROS2 Humble + MAVROS      │
                             │   ros2_ws/ (volume-mount)   │
                             └─────────────────────────────┘
```

Two containers share a private Docker network (`sailnet`):

| Container | Role |
|-----------|------|
| `sailboat-sitl` | ArduPilot Rover SITL, sailboat frame, MAVProxy router |
| `sailboat-ros2` | ROS2 Humble + MAVROS bridge + your planning workspace |

---

## Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) | ≥ 4.x | Enable WSL2 backend on Windows |
| [Mission Planner](https://ardupilot.org/planner/docs/mission-planner-installation.html) | Any recent | Free download from ardupilot.org |
| Python 3.10+ (optional) | — | Only needed to run wind scripts on your host |
| pymavlink (optional) | — | `pip install pymavlink` — for wind scripts on host |

> **WSL2 backend**: In Docker Desktop → Settings → General, ensure  
> *"Use the WSL 2 based engine"* is checked.

---

## First-time build

> **Build time: 25–40 minutes** the first time due to ArduPilot C++ compilation.  
> Subsequent `docker compose up` starts in ~10 seconds.

```powershell
cd C:\Users\hcl14\sailboat-sim
docker compose build
```

To rebuild only one image:

```powershell
docker compose build sitl
docker compose build ros2
```

---

## Starting the simulation

```powershell
cd C:\Users\hcl14\sailboat-sim
docker compose up
```

You should see MAVProxy startup text in the `sitl` logs and MAVROS bridge messages
in the `ros2` logs.  To watch only one service:

```powershell
docker compose logs -f sitl
docker compose logs -f ros2
```

To run in the background (detached):

```powershell
docker compose up -d
```

---

## Connecting Mission Planner

MAVProxy pushes MAVLink directly to the Windows host via `host.docker.internal`.
Mission Planner listens (binds) on port 14550 — no Docker port mapping is involved,
so there is no socket conflict.

1. Launch Mission Planner on your Windows machine.
2. In the top-right connection dropdown, select **UDP**.
3. Click **Connect**.
4. In the port dialog enter **14550** (leave the host/IP field blank or as `0.0.0.0`).
5. Click **OK**.

The map should center on the Gulf of Maine and you should see the sailboat icon.

> **Tip**: If the connection times out, check that the `sitl` container is healthy
> and that no Windows Firewall rule is blocking inbound UDP on port 14550:
> ```powershell
> docker compose ps
> netsh advfirewall firewall add rule name="ArduPilot SITL" protocol=UDP dir=in localport=14550 action=allow
> ```

---

## Visualising with Foxglove Studio

[Foxglove Studio](https://studio.foxglove.dev) is a free browser-based ROS 2 visualiser.
The `foxglove_bridge` starts automatically inside the `ros2` container on port **8765**.

### Connecting

1. Open <https://studio.foxglove.dev> (or the desktop app).
2. Click **Open connection → Foxglove WebSocket**.
3. Enter `ws://localhost:8765` and click **Open**.

### Recommended panels

| Panel | Topic | What you see |
|-------|-------|-------------|
| **Map** | `/mavros/global_position/global` | Live GPS position + breadcrumb trail |
| **Map** | `/sailboat/target` | History of all commanded waypoints |
| **Plot** | `/mavros/wind_estimation` | Wind speed and direction over time |
| **Raw Messages** | `/mavros/state` | Armed / mode status |

### Showing the waypoint trail

The planner node publishes the active target to `/sailboat/target` as a `NavSatFix`
every planning tick.  Foxglove accumulates every published message and plots each one
as a separate dot, giving you a complete trail of where the planner has been
commanding the boat.

To configure the Map panel:
1. Add a **Map** panel and set **Topic** to `/sailboat/target`.
2. In the panel settings set **Point size** to something visible (e.g. 6).
3. Foxglove shows all historical messages by default — no extra configuration needed.

For the GPS track, add a second **Map** panel with topic
`/mavros/global_position/global` and enable **Follow mode → Follow** to keep the
boat centred as it moves.

> **Tip**: You can overlay both layers in a single Map panel by adding multiple
> topics — click the **+** icon next to the topic field in the panel settings.

---

## Running wind scripts

Wind scripts connect via pymavlink and update `SIM_WIND_SPD`, `SIM_WIND_DIR`, and
`SIM_WIND_TURBULANCE` in real time.  Run them on your **Windows host** (requires
`pip install pymavlink`) or from inside the SITL container.

### From your Windows host

Mission Planner uses port 14550, so wind scripts from Windows connect on port **14552**
(mapped to the container's internal MAVLink listener on 14550).

```powershell
# Install pymavlink once
pip install pymavlink

# Steady 6 m/s westerly
python scripts/wind/steady.py --port 14552 --speed 6 --dir 270

# Gusty south-westerly with ±3 m/s gusts and ±20° direction variance
python scripts/wind/gusty.py --port 14552 --speed 7 --dir 225 --gust-sigma 3 --dir-sigma 20

# Direction oscillates ±30° over a 2-minute period
python scripts/wind/sinusoidal.py --port 14552 --speed 5 --dir 270 --dir-amp 30 --period 120
```

### From inside the SITL container

```powershell
docker exec -it sailboat-sitl bash
python3 /wind_scripts/steady.py --host sitl --speed 6 --dir 270
```

### Writing a custom wind profile

Copy `scripts/wind/custom_template.py`, rename it, and override `_compute_wind()`:

```python
def _compute_wind(self, elapsed_seconds: float):
    # elapsed_seconds counts from when run() was called
    speed = 5.0 + 2.0 * my_weather_model(elapsed_seconds)
    direction = 270.0
    turbulence = 0.15
    return speed, direction, turbulence
```

### Wind direction convention

```
        0° (N)
        ↑
270° ───┼─── 90°    Degrees = where wind is coming FROM
        ↓
       180° (S)
```

---

## ROS2 development

### Entering the container

```powershell
docker exec -it sailboat-ros2 bash
```

ROS2 Humble and MAVROS are automatically sourced in every bash session.

### Building your workspace

```bash
# Inside the ros2 container
cd /ros2_ws
colcon build --symlink-install
source install/setup.bash
```

Because `./ros2_ws/` is volume-mounted, files you edit on Windows are immediately
visible inside the container — no rebuild needed for Python changes when using
`--symlink-install`.

### Running the example planner node

```bash
# Inside ros2 container, after colcon build
ros2 run sailboat_planning example_planner
```

You should see position and wind logs in the terminal.

### Monitoring MAVROS topics

```bash
# List all MAVROS topics
ros2 topic list | grep mavros

# Live GPS fix
ros2 topic echo /mavros/global_position/global

# Wind vector
ros2 topic echo /mavros/wind_estimation

# Vehicle state (armed/mode)
ros2 topic echo /mavros/state
```

### Adding a new ROS2 package

```bash
# Inside ros2 container
cd /ros2_ws/src
ros2 pkg create my_algorithm \
    --build-type ament_python \
    --dependencies rclpy mavros_msgs sensor_msgs geographic_msgs

cd /ros2_ws
colcon build --packages-select my_algorithm --symlink-install
```

### Arming and switching to GUIDED mode

From Python (inside your node):

```python
# Use the arm_and_guide() helper in SailboatPlannerNode, or call services directly:
ros2 service call /mavros/set_mode mavros_msgs/srv/SetMode "{custom_mode: GUIDED}"
ros2 service call /mavros/cmd/arming mavros_msgs/srv/CommandBool "{value: true}"
```

---

## Tuning boat parameters

All ArduPilot parameters for the sailboat are in [config/boat_params.parm](config/boat_params.parm).
Edit them on Windows with any text editor, then restart the simulation to apply:

```powershell
# Restart SITL container (fast — no rebuild)
docker compose restart sitl

# Or do a full wipe + reload:
./scripts/reset_sim.sh
```

Key parameters to tune for your boat:

| Parameter | What it controls | Where to start |
|-----------|-----------------|----------------|
| `SAIL_NO_GO_ANGLE` | Half-width of the no-go zone | 40° (racing), 50° (cruiser) |
| `SAIL_ANGLE_IDEAL` | Sail angle of attack for max drive | 20–30° |
| `SAIL_HEEL_ANGLE` | Heel angle that triggers reefing | Stability-dependent |
| `WP_RADIUS` | Waypoint acceptance circle (m) | 5–15 m |
| `CRUISE_SPEED` | Target boat speed (m/s) | 1.5–3 m/s |
| `ATC_STR_RAT_P/I/D` | Rudder heading PID | Tune to boat response |

> **Tip**: You can change parameters live via Mission Planner (Config → Full Parameter List →
> Write Params). Those changes go to the in-container EEPROM only. Because `WIPE_EEPROM=true`,
> they are lost on the next restart. To make a tuned value permanent, copy it manually into
> [config/boat_params.parm](config/boat_params.parm) on Windows.

---

## Resetting the simulation

Full parameter wipe (loads only what is in the `.parm` files):

```powershell
# PowerShell — from the sailboat-sim directory
$env:WIPE_EEPROM="true"; docker compose restart sitl; Remove-Item env:WIPE_EEPROM
```

Or use the helper script (Git Bash / WSL):

```bash
./scripts/reset_sim.sh
```

To move the home position: edit `SIM_HOME_LAT` / `SIM_HOME_LON` in `.env`, then restart.

---

## Stopping the simulation

```powershell
docker compose down        # stop and remove containers (data is lost)
docker compose stop        # pause without removing
docker compose down --rmi local   # also remove built images (frees disk)
```

---

## Project layout

```
sailboat-sim/
├── docker-compose.yml          — Service definitions and port mappings
├── .env                        — Editable config (home position, ports, ArduPilot tag)
├── Dockerfile.sitl             — ArduPilot SITL image (Ubuntu 22.04 + waf build)
├── Dockerfile.ros2             — ROS2 Humble + MAVROS + foxglove_bridge image
├── .dockerignore
├── .gitignore
├── foxglovelayout.json         — Foxglove Studio saved layout (GPS track + waypoint trail)
│
├── config/
│   ├── boat_params.parm        — Sailboat ArduPilot parameters (edit for your boat)
│   ├── sitl_defaults.parm      — SITL sensor noise + starting wind
│   └── physics_tuning.parm     — Environment conditions + realism tuning (waves, tide,
│                                  hardcoded-limit documentation, Beaufort reference)
│
├── scripts/
│   ├── start_sitl.sh           — SITL container entrypoint
│   ├── start_ros2.sh           — ROS2 container entrypoint (MAVROS + foxglove_bridge)
│   ├── reset_sim.sh            — Force EEPROM wipe and restart
│   └── wind/
│       ├── wind_base.py        — pymavlink base class (shared by all scripts)
│       ├── steady.py           — Constant wind
│       ├── gusty.py            — Random Gaussian gusts
│       ├── sinusoidal.py       — Sinusoidal speed/direction variation
│       └── custom_template.py  — Template for custom profiles
│
└── ros2_ws/                    — Volume-mounted ROS2 workspace
    └── src/
        └── sailboat_planning/  — Example package (copy and extend)
            ├── package.xml
            ├── setup.py
            ├── setup.cfg              — routes console_scripts to lib/ (required by ros2 run)
            ├── resource/
            │   └── sailboat_planning  — ament resource index marker
            └── sailboat_planning/
                ├── __init__.py
                └── example_planner_node.py
                                       — subscribes GPS + wind, arms in GUIDED, sends waypoints
                                       — publishes /sailboat/target (NavSatFix) for Foxglove map
```

---

## Troubleshooting

### Mission Planner says "No Heartbeat Packets Received"

1. Confirm the `sitl` container is running and healthy:
   ```powershell
   docker compose ps
   docker compose logs sitl
   ```
2. Confirm port 14550 UDP is not blocked by Windows Firewall.  
   In PowerShell (Admin): `netsh advfirewall firewall add rule name="ArduPilot SITL" protocol=UDP dir=in localport=14550 action=allow`
3. In Mission Planner verify: UDP connection, host `127.0.0.1`, port `14550`.

### MAVROS shows "No heartbeat from FCU"

The ros2 container starts before the SITL binary finishes booting (~30 s).
Wait a minute and check logs: `docker compose logs -f ros2`.  
MAVROS automatically reconnects once the SITL is ready.

### `colcon build` fails with missing package

```bash
# Inside ros2 container
apt-get install -y ros-humble-<package-name>
colcon build --symlink-install
```

### Wind script says "Connection timed out"

- Ensure the SITL container is running.
- Verify your host Python can reach port 14550: `python -c "import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.sendto(b'x',(\"127.0.0.1\",14550)); print('ok')"`
- Run the script from inside the container instead: `docker exec -it sailboat-sitl python3 /wind_scripts/steady.py`

### Docker build fails at waf step

This usually means a network issue during package download.  Run:
```powershell
docker compose build --no-cache sitl
```

### Change the ArduPilot version

Edit `ARDUPILOT_TAG` in `.env` then rebuild:
```powershell
docker compose build sitl
```
Valid values (branch names on https://github.com/ArduPilot/ardupilot):
- `Rover-4.5` — latest stable branch (default)
- `Rover-4.4`, `Rover-4.3` — older stable branches
- `master` — bleeding edge
- A specific release tag, e.g. `ArduRover-4.5.7`

---

*Built with [Claude Code](https://claude.ai/code)*
