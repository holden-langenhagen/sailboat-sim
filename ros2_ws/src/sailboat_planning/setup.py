from setuptools import setup

package_name = "sailboat_planning"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        # ament resource index marker — required for `ros2 run` to find executables
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="user",
    maintainer_email="user@example.com",
    description="Example sailboat path-planning package using MAVROS",
    license="MIT",
    entry_points={
        "console_scripts": [
            "example_planner = sailboat_planning.example_planner_node:main",
        ],
    },
)
