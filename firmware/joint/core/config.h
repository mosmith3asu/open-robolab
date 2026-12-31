// The numbers of the joint that this firmware moves: the shoulder (J2), built as the test joint.
#pragma once

#include <cstdint>

struct JointConfig {
    // Must match the joint. The first four come from the files in hardware/.
    float gear_ratio = 36.0f;            // motor turns per joint turn (motor-choice)
    float min_rad = -1.92f;              // full range, which nobody can widen (joint-layout)
    float max_rad = 1.92f;
    float max_speed_rad_s = 1.76f;       // docs/joint-loads.md
    int steps_per_turn = 200 * 16;       // of the motor: 1.8 degree steps, split in 16 by the driver's MS pins
    int direction = 1;                   // -1 if the joint turns backward

    // Home switch, as on the test joint. `zero` measures where the edge really is.
    float edge_rad = 0.0f;               // joint angle where the switch changes
    int pressed_side = 1;                // 1: pressed above the edge, -1: below it

    // Magnet sensor on the joint's output. The test joint has one, to measure slack and to notice lost steps
    int output_direction = 1;            // -1 if it counts down while the joint turns forward
    float lost_steps_rad = 0.05f;        // further apart than this ...
    float lost_steps_s = 0.1f;           // ... for this long means lost steps

    // Motion. Nothing reports a stepper that slips, so the steps never change speed faster than `stop`
    float ramp_time_s = 0.25f;           // from standstill to full speed, for moves of its own
    float stop_time_s = 0.125f;          // from full speed to standstill, when it has to be quick
    float homing_speed_rad_s = 0.20f;
    float edge_speed_rad_s = 0.05f;      // for the last approach to the edge
    float edge_margin_rad = 0.05f;       // how far past the edge that approach starts

    // Motor supply
    float lowest_supply_v = 18.0f;       // below this, the motor has lost its power
    float supply_divider = 11.0f;        // 100 kOhm and 10 kOhm
};

constexpr uint32_t UPDATE_RATE_HZ = 200;
constexpr uint32_t UPDATE_US = 1000000 / UPDATE_RATE_HZ;
constexpr float UPDATE_S = 1.0f / UPDATE_RATE_HZ;
