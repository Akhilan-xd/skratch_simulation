#!/usr/bin/env python3
# Copyright (c) 2026 b-it-bots, Hochschule Bonn-Rhein-Sieg
"""Send a one-shot joint target to JointPositionCommander.

This helper avoids long ``ros2 topic pub`` commands by accepting either:

1) Seven individual values:
   ros2 run skratch_manipulation send_joint_target.py 0 0 0 0 0 0 0

2) A compact list string:
   ros2 run skratch_manipulation send_joint_target.py --pos "{0,0,0,0,0,0,0}"
   ros2 run skratch_manipulation send_joint_target.py --pos "[0, 0, 0, 0, 0, 0, 0]"

It publishes ``std_msgs/Float64MultiArray`` on ``/target_positions`` by default.
"""

from __future__ import annotations

import argparse
import re

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray


def _parse_pos_string(raw: str) -> list[float]:
    """Parse positions from formats like '{1,2,...}' or '[1, 2, ...]' or '1,2,...'."""
    cleaned = raw.strip()
    cleaned = cleaned.strip("{}[]()")
    parts = [p for p in re.split(r"[\s,]+", cleaned) if p]
    try:
        return [float(p) for p in parts]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Could not parse --pos values from: {raw!r}"
        ) from exc


def _resolve_positions(args: argparse.Namespace) -> list[float]:
    if args.pos is not None:
        values = _parse_pos_string(args.pos)
    else:
        values = list(args.positions)

    if len(values) != 7:
        raise argparse.ArgumentTypeError(
            f"Expected exactly 7 joint values, got {len(values)}."
        )
    return values


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Send one joint-space target to /target_positions."
    )
    parser.add_argument(
        "positions",
        nargs="*",
        type=float,
        help="Seven joint values in radians (alternative to --pos).",
    )
    parser.add_argument(
        "--pos",
        type=str,
        default=None,
        help='Compact list, e.g. "{0,0,0,0,0,0,0}" or "0,0,0,0,0,0,0".',
    )
    parser.add_argument(
        "--topic",
        type=str,
        default="/target_positions",
        help="Target topic (default: /target_positions).",
    )
    args = parser.parse_args()

    try:
        target = _resolve_positions(args)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))

    rclpy.init()
    node = Node("send_joint_target")
    pub = node.create_publisher(Float64MultiArray, args.topic, 10)

    msg = Float64MultiArray()
    msg.data = target

    # Publish multiple times briefly to avoid missing slow subscriber startup.
    for _ in range(5):
        pub.publish(msg)
        rclpy.spin_once(node, timeout_sec=0.05)

    node.get_logger().info(f"Sent target to {args.topic}: {target}")
    node.destroy_node()
    rclpy.try_shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
