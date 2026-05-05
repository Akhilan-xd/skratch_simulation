#!/usr/bin/env python3
# Copyright (c) 2025 b-it-bots, Hochschule Bonn-Rhein-Sieg
"""Joint Position Commander Node for the Kinova Gen3 7-DOF arm.

Drives the arm to a commanded joint-space target by publishing a smooth,
interpolated trajectory to /joint_states. Motion uses a smoothstep easing
function so both the start and end of every move are acceleration-limited.

Usage
-----
  # 1. Launch the full setup (arm + commander + RViz):
  ros2 launch skratch_manipulation joint_position_commander.launch.py

    # 2. In another terminal, send a target (7 angles in radians):
  ros2 topic pub --once /target_joint_state sensor_msgs/msg/JointState \\
    "{name: ['kinova_joint_1','kinova_joint_2','kinova_joint_3', \\
                         'kinova_joint_4','kinova_joint_5','kinova_joint_6','kinova_joint_7'], \\
            position: [0.0, 0.26, 3.14, -2.27, 0.0, 0.0, 0.0]}"

  # 3. Alternatively, run the node standalone and tune parameters:
  ros2 run skratch_manipulation joint_position_commander.py \\
    --ros-args -p duration:=5.0 -p prefix:=kinova_

ROS2 Parameters
---------------
  ~prefix          (str,   default: "kinova_")  TF prefix for all joint names.
  ~duration        (float, default: 3.0)        Travel time in seconds.
  ~publish_rate    (float, default: 50.0)       Publish rate in Hz.
    ~home_position   (list,  default: [0.0]*7)    Initial joint angles in radians.

Topics
------
  Subscribes : /target_joint_state  (sensor_msgs/JointState)  – target angles
  Publishes  : /joint_states        (sensor_msgs/JointState)  – current angles
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64MultiArray


class JointPositionCommander(Node):
    """Publishes smooth joint trajectories to /joint_states.

    On receiving a target on /target_joint_state the node interpolates
    from the current pose to the goal over ``duration`` seconds using a
    smoothstep easing curve (zero velocity at both ends of the motion).
    """

    # Short suffixes – a configurable ``prefix`` is prepended at runtime.
    _JOINT_SUFFIXES: list[str] = [
        "joint_1", "joint_2", "joint_3", "joint_4",
        "joint_5", "joint_6", "joint_7",
    ]

    # Keep bounds aligned with 7 joints; no additional clamping by default.
    _JOINT_LIMITS: list[tuple[float, float] | None] = [
        None,
        None,
        None,
        None,
        None,
        None,
        None,
    ]

    def __init__(self) -> None:
        super().__init__("joint_position_commander")

        # ── Parameters ──────────────────────────────────────────────────
        self.declare_parameter("prefix", "kinova_")
        self.declare_parameter("duration", 3.0)
        self.declare_parameter("publish_rate", 50.0)
        self.declare_parameter("home_position", [0.0] * 7)

        prefix   = self.get_parameter("prefix").value
        self._duration = float(self.get_parameter("duration").value)
        rate_hz  = float(self.get_parameter("publish_rate").value)
        home     = list(self.get_parameter("home_position").value)

        if len(home) != len(self._JOINT_SUFFIXES):
            self.get_logger().warn(
                f"home_position must have {len(self._JOINT_SUFFIXES)} values; "
                "falling back to zeros."
            )
            home = [0.0] * len(self._JOINT_SUFFIXES)

        self._joint_names: list[str] = [
            f"{prefix}{s}" for s in self._JOINT_SUFFIXES
        ]

        # ── Motion state ────────────────────────────────────────────────
        self._current_pos: list[float] = list(home)
        self._start_pos:   list[float] = list(home)
        self._goal_pos:    list[float] = list(home)
        self._motion_start_time = None
        self._in_motion: bool = False

        # ── ROS interfaces ───────────────────────────────────────────────
        self._js_pub = self.create_publisher(JointState, "/joint_states", 10)

        self._target_sub = self.create_subscription(
            JointState,
            "/target_joint_state",
            self._target_callback,
            10,
        )

        # Simpler alternative: publish only 7 numbers in order, no joint names needed.
        # ros2 topic pub --once /target_positions std_msgs/msg/Float64MultiArray \
        #   "{data: [0.0, 0.26, 3.14, -2.27, 0.0, 0.0, 0.0]}"
        self._positions_sub = self.create_subscription(
            Float64MultiArray,
            "/target_positions",
            self._positions_callback,
            10,
        )

        period = 1.0 / rate_hz
        self._timer = self.create_timer(period, self._publish_joint_state)

        self.get_logger().info(
            "\n  Joint Position Commander ready."
            f"\n  Joints  : {self._joint_names}"
            f"\n  Home    : {[f'{p:.3f}' for p in home]}"
            f"\n  Duration: {self._duration} s"
            "\n  Publish to /target_joint_state (sensor_msgs/JointState) to move."
        )

    # ── Callbacks ────────────────────────────────────────────────────────

    def _target_callback(self, msg: JointState) -> None:
        """Accept a new target position and begin moving towards it."""
        n = len(self._joint_names)

        if len(msg.position) != n:
            self.get_logger().warn(
                f"Expected {n} joint positions, got {len(msg.position)}. "
                "Message ignored."
            )
            return

        clamped = self._clamp_positions(list(msg.position))

        self._start_pos         = list(self._current_pos)
        self._goal_pos          = clamped
        self._motion_start_time = self.get_clock().now()
        self._in_motion         = True

        self.get_logger().info(
            f"Moving to: {[f'{p:.3f}' for p in clamped]}"
        )

    def _positions_callback(self, msg: Float64MultiArray) -> None:
        """Accept a plain list of 7 joint angles (radians) and move to them."""
        n = len(self._joint_names)
        if len(msg.data) != n:
            self.get_logger().warn(
                f"Expected {n} values, got {len(msg.data)}. Message ignored."
            )
            return
        # Reuse the same motion logic as the JointState callback.
        target = JointState()
        target.position = list(msg.data)
        self._target_callback(target)

    # ── Timer callback ───────────────────────────────────────────────────

    def _publish_joint_state(self) -> None:
        """Interpolate toward the goal and publish the current joint state."""
        now = self.get_clock().now()

        if self._in_motion and self._motion_start_time is not None:
            elapsed = (now - self._motion_start_time).nanoseconds * 1e-9
            alpha   = self._smooth_step(elapsed / self._duration)

            self._current_pos = [
                s + alpha * (g - s)
                for s, g in zip(self._start_pos, self._goal_pos)
            ]

            if elapsed >= self._duration:
                self._current_pos = list(self._goal_pos)
                self._in_motion   = False
                self.get_logger().info("Goal reached.")

        msg               = JointState()
        msg.header.stamp  = now.to_msg()
        msg.name          = self._joint_names
        msg.position      = self._current_pos
        self._js_pub.publish(msg)

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _smooth_step(t: float) -> float:
        """Smoothstep easing function  3t² – 2t³  (C1-continuous)."""
        t = max(0.0, min(1.0, t))
        return t * t * (3.0 - 2.0 * t)

    def _clamp_positions(self, positions: list[float]) -> list[float]:
        """Clamp joint angles to within the robot's physical limits."""
        clamped: list[float] = []
        for i, pos in enumerate(positions):
            limit = self._JOINT_LIMITS[i]
            if limit is None:
                clamped.append(pos)
                continue

            lo, hi = limit
            c = max(lo, min(hi, pos))
            if c != pos:
                self.get_logger().warn(
                    f"joint_{i + 1}: {pos:.3f} rad is outside [{lo}, {hi}] "
                    f"– clamped to {c:.3f} rad."
                )
            clamped.append(c)
        return clamped


# ── Entry point ──────────────────────────────────────────────────────────────

def main(args=None) -> None:
    rclpy.init(args=args)
    node = JointPositionCommander()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
