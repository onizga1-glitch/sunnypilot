"""Offline LKAS observation tool. No actuator or CAN output."""

import argparse
import json
import math
from collections import Counter


def observe(row):
    required = (
        "speed_kph", "lkas_option", "cruise",
        "lfa_active", "steering_pressed",
        "blinker", "can_valid", "steer_fault",
        "data_fresh", "ldw_left", "ldw_right",
    )

    if any(key not in row for key in required):
        return "INVALID_DATA"

    speed = row["speed_kph"]

    if type(speed) not in (float, int):
        return "INVALID_DATA"

    if not math.isfinite(speed) or speed < -1e-6:
        return "INVALID_DATA"

    for key in required[2:]:
        if type(row[key]) is not bool:
            return "INVALID_DATA"

    if not row["can_valid"] or not row["data_fresh"]:
        return "INVALID_DATA"

    if row["steer_fault"]:
        return "STEER_FAULT"

    if row["lfa_active"]:
        return "LFA_EXISTING"

    if row["cruise"]:
        return "CRUISE_AVAILABLE"

    if type(row["lkas_option"]) is not int:
        return "INVALID_DATA"

    if row["lkas_option"] == 6:
        return "LKAS_OFF"

    if row["lkas_option"] != 2:
        return "LKAS_UNKNOWN"

    if speed < 60:
        return "STANDBY"

    if row["steering_pressed"]:
        return "DRIVER_OVERRIDE"

    if row["blinker"]:
        return "BLINKER"

    if row["ldw_left"] and row["ldw_right"]:
        return "AMBIGUOUS_WARNING"

    if row["ldw_left"]:
        return "LEFT_WARNING_OBSERVED"

    if row["ldw_right"]:
        return "RIGHT_WARNING_OBSERVED"

    return "MONITOR_ONLY"


def self_test():
    base = dict(
        speed_kph=70,
        lkas_option=2,
        cruise=False,
        lfa_active=False,
        steering_pressed=False,
        blinker=False,
        can_valid=True,
        steer_fault=False,
        data_fresh=True,
        ldw_left=False,
        ldw_right=False,
    )

    cases = [
        ("Normal", {}, "MONITOR_ONLY"),
        ("Cruise ON", {"cruise": True}, "CRUISE_AVAILABLE"),
        ("LFA active", {"lfa_active": True}, "LFA_EXISTING"),
        ("LKAS OFF", {"lkas_option": 6}, "LKAS_OFF"),
        ("Unknown option", {"lkas_option": 0}, "LKAS_UNKNOWN"),
        ("Speed 59", {"speed_kph": 59}, "STANDBY"),
        ("Speed 60", {"speed_kph": 60}, "MONITOR_ONLY"),
        ("Driver steering", {"steering_pressed": True}, "DRIVER_OVERRIDE"),
        ("Blinker", {"blinker": True}, "BLINKER"),
        ("Invalid CAN", {"can_valid": False}, "INVALID_DATA"),
        ("Stale data", {"data_fresh": False}, "INVALID_DATA"),
        ("Steer fault", {"steer_fault": True}, "STEER_FAULT"),
        ("Left warning", {"ldw_left": True}, "LEFT_WARNING_OBSERVED"),
        ("Right warning", {"ldw_right": True}, "RIGHT_WARNING_OBSERVED"),
        ("Both warnings", {"ldw_left": True, "ldw_right": True},
         "AMBIGUOUS_WARNING"),
    ]

    cases.extend([
        ("Tiny negative", {"speed_kph": -1e-18}, "STANDBY"),
        ("Negative speed", {"speed_kph": -1}, "INVALID_DATA"),
        ("Boolean speed", {"speed_kph": True}, "INVALID_DATA"),
        ("Invalid option", {"lkas_option": 2.0}, "INVALID_DATA"),
        ("NaN speed", {"speed_kph": float("nan")}, "INVALID_DATA"),
    ])

    for name, changes, expected in cases:
        result = observe(base | changes)
        assert result == expected, (name, result)
        print(f"{name:20} PASS")

    print("ALL 20 TESTS PASSED")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--input")
    args = parser.parse_args()

    if args.self_test:
        self_test()

    elif args.input:
        counts = Counter()

        with open(args.input) as f:
            for line in f:
                if line.strip():
                    counts[observe(json.loads(line))] += 1

        for state, count in counts.most_common():
            print(state, count)

    else:
        parser.print_help()
