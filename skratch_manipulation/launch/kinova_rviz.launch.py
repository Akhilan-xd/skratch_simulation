#!/usr/bin/env python3
# Copyright (c) 2025 b-it-bots, Hochschule Bonn-Rhein-Sieg
#
# Launch the Kinova Gen3 7-DOF arm in RViz.
#
# Modes
# -----
#   use_commander:=false  -> interactive joint sliders (joint_state_publisher_gui)
#   use_commander:=true   -> programmatic commander (/target_joint_state)
#
# Usage
# -----
#   ros2 launch skratch_manipulation kinova_rviz.launch.py
#   ros2 launch skratch_manipulation kinova_rviz.launch.py use_commander:=true
#   ros2 launch skratch_manipulation kinova_rviz.launch.py gripper:=robotiq_2f_85

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import (
    Command,
    FindExecutable,
    LaunchConfiguration,
    PathJoinSubstitution,
)
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():

    # ── Declare arguments ──────────────────────────────────────────────
    declare_gripper = DeclareLaunchArgument(
        "gripper",
        default_value="",
        description='Gripper model: "" (none), "robotiq_2f_85", "robotiq_2f_140"',
    )

    declare_prefix = DeclareLaunchArgument(
        "prefix",
        default_value="",
        description="TF prefix applied to all joint/link names",
    )

    declare_use_rviz = DeclareLaunchArgument(
        "use_rviz",
        default_value="true",
        description="Launch RViz2",
    )

    declare_use_commander = DeclareLaunchArgument(
        "use_commander",
        default_value="false",
        description="Use programmatic joint_position_commander instead of joint_state_publisher_gui",
    )

    declare_duration = DeclareLaunchArgument(
        "duration",
        default_value="3.0",
        description="[commander mode] trajectory duration in seconds",
    )

    declare_publish_rate = DeclareLaunchArgument(
        "publish_rate",
        default_value="50.0",
        description="[commander mode] joint-state publish rate in Hz",
    )

    # ── Robot description via xacro ────────────────────────────────────
    robot_description_content = Command(
        [
            PathJoinSubstitution([FindExecutable(name="xacro")]),
            " ",
            PathJoinSubstitution(
                [
                    FindPackageShare("kortex_description"),
                    "robots",
                    "gen3.xacro",
                ]
            ),
            " arm:=gen3",
            " dof:=7",
            " gripper:=",
            LaunchConfiguration("gripper"),
            " prefix:=",
            LaunchConfiguration("prefix"),
            " use_fake_hardware:=true",
            " sim_gazebo:=false",
        ]
    )

    robot_description = {
        "robot_description": ParameterValue(robot_description_content, value_type=str)
    }

    # ── Nodes ──────────────────────────────────────────────────────────

    robot_state_publisher_node = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        output="screen",
        parameters=[robot_description],
    )

    # joint_state_publisher_gui gives interactive sliders for every joint –
    # the "actuate a bit" experience without any controller or real hardware.
    joint_state_publisher_gui_node = Node(
        package="joint_state_publisher_gui",
        executable="joint_state_publisher_gui",
        output="screen",
        condition=UnlessCondition(LaunchConfiguration("use_commander")),
    )

    # Programmatic commander, enabled with use_commander:=true
    joint_position_commander_node = Node(
        package="skratch_manipulation",
        executable="joint_position_commander.py",
        name="joint_position_commander",
        output="screen",
        condition=IfCondition(LaunchConfiguration("use_commander")),
        parameters=[
            {
                "prefix": LaunchConfiguration("prefix"),
                "duration": LaunchConfiguration("duration"),
                "publish_rate": LaunchConfiguration("publish_rate"),
            }
        ],
    )

    rviz_config_file = os.path.join(
        get_package_share_directory("skratch_manipulation"),
        "config",
        "rviz",
        "kinova_arm.rviz",
    )

    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        arguments=["-d", rviz_config_file],
        output="screen",
        condition=IfCondition(LaunchConfiguration("use_rviz")),
    )

    

    return LaunchDescription(
        [
            declare_gripper,
            declare_prefix,
            declare_use_rviz,
            declare_use_commander,
            declare_duration,
            declare_publish_rate,
            robot_state_publisher_node,
            joint_state_publisher_gui_node,
            joint_position_commander_node,
            rviz_node,
        ]
    )
