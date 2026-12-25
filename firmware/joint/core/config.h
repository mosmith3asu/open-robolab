// The numbers of the joint that this firmware moves: the shoulder (J2), built as the test joint.
#pragma once

#include <cstdint>

struct JointConfig {
    // Must match the joint. The first four come from the files in hardware/.
    float gear_ratio = 36.0f;            // motor turns per joint turn (motor-choice)
    float min_rad = -1.92f;              // full range, which nobody can widen (joint-layout)
    float max_rad = 1.92f;
    float max_speed_rad_s = 1.76f;       // docs/joint-loads.md
    uint16_t max_current_ma = 2380;      // 85% of the 2.8 A motor (motor-choice)
    int direction = 1;                   // -1 if a positive driver count turns the joint backward

    // Home switch, as proposed for the test joint. `zero` measures where the edge really is.
    float edge_rad = 0.0f;               // joint angle where the switch changes
    int pressed_side = 1;                // 1: pressed above the edge, -1: below it
    uint8_t switch_bit = 0;              // which bit of the driver's input byte. The manual is unclear
    uint8_t switch_pressed_level = 0;    // its value when pressed

    // Magnet sensor on the joint's output, only on the test joint, to measure slack
    int output_direction = 1;            // -1 if it counts down while the joint turns forward

    // Driver
    uint16_t driver_id = 1;
    uint8_t ramp = 255;                  // the firmware plans the ramp itself, so the driver uses its fastest

    // Behavior. Most are from the table in docs/driver-choice.md.
    float ramp_time_s = 0.25f;           // from standstill to full speed
    float look_ahead_s = 0.05f;          // how far ahead of the plan the driver's target is
    float blocked_rad = 0.10f;           // further behind than this ...
    float blocked_s = 0.5f;              // ... for this long
    float largest_lead_rad = 0.12f;      // the plan waits for a joint that is this far behind
    int missed_replies = 3;              // updates without an answer from the driver
    float homing_speed_rad_s = 0.20f;
    float edge_speed_rad_s = 0.05f;      // for the last approach to the edge
    float edge_margin_rad = 0.05f;       // how far past the edge that approach starts
};

constexpr uint32_t UPDATE_RATE_HZ = 200;
constexpr float UPDATE_S = 1.0f / UPDATE_RATE_HZ;
