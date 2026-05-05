# skratch_manipulation

Utilities for visualizing and commanding the Kinova Gen3 arm in the Skratch workspace.
This package currently provides a clean RViz-based setup plus a programmatic joint-state
commander. All MoveIt2-specific launch files, configs, and scripts have been removed.

## Current package structure

```text
skratch_manipulation/
├── CMakeLists.txt
├── package.xml
├── README.md
├── journal.txt
├── config/
│   └── rviz/
│       └── kinova_arm.rviz
├── launch/
│   ├── joint_position_commander.launch.py
│   └── kinova_rviz.launch.py
├── scripts/
│   ├── joint_position_commander.py
│   └── send_joint_target.py
├── urdf/
│   ├── kinova_arm.urdf
│   └── kinova_arm.urdf.xacro
└── worlds/
    └── manipulation_lab.sdf
```

## What each file does

### Launch files

- `launch/kinova_rviz.launch.py`
  - Starts `robot_state_publisher`
  - Opens RViz with the Kinova model
  - Can use either interactive joint sliders or the commander node

- `launch/joint_position_commander.launch.py`
  - Starts `robot_state_publisher`
  - Starts the joint position commander node
  - Opens RViz if `use_rviz:=true`

### Scripts

- `scripts/joint_position_commander.py`
  - Subscribes to `/target_joint_state` (`sensor_msgs/msg/JointState`)
  - Also subscribes to `/target_positions` (`std_msgs/msg/Float64MultiArray`)
  - Publishes smooth interpolated motion on `/joint_states`

- `scripts/send_joint_target.py`
  - Small helper to publish one target to `/target_positions`
  - Useful when you do not want to type a long `ros2 topic pub` command

### Robot description

- `urdf/kinova_arm.urdf.xacro`
  - Source xacro for the arm description

- `urdf/kinova_arm.urdf`
  - Expanded URDF used by the launch files

### Visualization

- `config/rviz/kinova_arm.rviz`
  - RViz configuration for the arm view

### Simulation

- `worlds/manipulation_lab.sdf`
  - Gazebo world kept for simulation work if needed

## Build

From the workspace root:

```bash
colcon build --packages-select skratch_manipulation --symlink-install
source install/setup.bash
```

## Run the RViz-only setup

This is the clean default environment.

```bash
ros2 launch skratch_manipulation kinova_rviz.launch.py
```

Interactive slider mode:

```bash
ros2 launch skratch_manipulation kinova_rviz.launch.py use_commander:=false
```

Commander mode:

```bash
ros2 launch skratch_manipulation kinova_rviz.launch.py use_commander:=true
```

## Run the joint position commander

This starts the commander node directly with RViz:

```bash
ros2 launch skratch_manipulation joint_position_commander.launch.py
```

Useful launch arguments:

- `gripper`  : `""`, `robotiq_2f_85`, or `robotiq_2f_140`
- `prefix`   : TF prefix for the joints, default depends on launch file
- `use_rviz`  : `true` or `false`
- `duration`  : motion duration in seconds
- `publish_rate` : `/joint_states` publish rate in Hz

Examples:

```bash
ros2 launch skratch_manipulation joint_position_commander.launch.py use_rviz:=false
ros2 launch skratch_manipulation joint_position_commander.launch.py duration:=5.0 publish_rate:=50.0
```

## Publish a target joint state

### Option 1: publish a Float64MultiArray

Use the helper script:

```bash
ros2 run skratch_manipulation send_joint_target.py 0 0 0 0 0 0 0
```

Or use the compact list form:

```bash
ros2 run skratch_manipulation send_joint_target.py --pos "[0, 0.26, 3.14, -2.27, 0, 0, 0]"
```

This publishes to `/target_positions` by default.

### Option 2: publish a JointState directly

```bash
ros2 topic pub --once /target_joint_state sensor_msgs/msg/JointState \
  "{name: ['kinova_joint_1','kinova_joint_2','kinova_joint_3',
           'kinova_joint_4','kinova_joint_5','kinova_joint_6','kinova_joint_7'],
    position: [0.0, 0.26, 3.14, -2.27, 0.0, 0.0, 0.0]}"
```

## Behavior of the commander node

The commander:

- keeps the current pose in memory
- interpolates toward the new target using a smoothstep curve
- publishes `/joint_states` continuously
- treats the target as a 7-joint arm in the published order

Subscribed topics:

- `/target_joint_state` - `sensor_msgs/msg/JointState`
- `/target_positions` - `std_msgs/msg/Float64MultiArray`

Published topic:

- `/joint_states` - `sensor_msgs/msg/JointState`

## Notes

- This package is now intentionally MoveIt2-free.
- If you want planning later, add it back in a separate package or branch.
- The current setup is meant to stay simple, stable, and easy to run in RViz.

### How to create a fork

1. Open the repository page on GitHub.
1. Click **Fork** in the top-right corner.
1. Choose your account or organization as the fork destination.
1. Wait for GitHub to create the copy of the repository under your account.
1. Clone your fork locally:

```bash
git clone <your-fork-url>
```

1. Add the original repository as an upstream remote so you can sync later:

```bash
git remote add upstream <original-repo-url>
git remote -v
```

1. Create a feature branch for manipulation work:

```bash
git checkout -b manipulation-dev
```

1. Make your changes, test them, and commit them.
1. Push the branch to your fork:

```bash
git push -u origin manipulation-dev
```

1. Open a pull request from your fork branch into the target branch of the original repository.

### Suggested development flow

- Fork the repository first.
- Create a branch for your work, for example `manipulation-dev`.
- Make and test changes locally.
- Push the branch to your fork.
- Open a pull request from the fork branch.

### Local-only option

- You can also create a new local manipulation branch directly in this workspace if you do not want to fork first.
- That is useful for quick experiments or private work before publishing changes.
