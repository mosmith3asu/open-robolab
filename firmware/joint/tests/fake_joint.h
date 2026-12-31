// Stands in for the driver, motor, gears, home switch and output sensor.
//
// Made up, because nobody has measured it: a blocked motor slips by whole step cycles, and a motor that
// doesn't meet anything never slips. So passing tests say nothing about the real motor's torque.
#pragma once

#include <algorithm>
#include <cmath>

#include "config.h"
#include "joint.h"

class FakeJoint {
public:
    JointConfig built;              // how the real joint is built. It may differ from the firmware's settings
    double true_rad = 0.4;          // where the joint really is
    double slack_rad = 0;           // of the gears, all of it on one side
    double wall_above = 10, wall_below = -10;  // something that blocks the joint
    double fall_rad_s = 0;          // how fast the load moves a released joint
    double supply_v = 24;
    bool sensor = true;
    bool motor_on = false;
    long steps = 0;                 // counted by the driver, with a sign
    int slips = 0;                  // cycles of four full steps
    double fastest_change = 0;      // of the step rate from one update to the next, in rad/s
    double fastest = 0;             // rad/s
    bool shorted = true;            // the relay
    bool enabled_while_shorted = false;
    bool bad_pulses = false;        // too close together or outside the update

    void enable(bool on) {
        if (on && shorted) enabled_while_shorted = true;
        if (on && !motor_on) grip();
        motor_on = on;
    }
    void short_windings(bool on) {
        if (on && motor_on) enabled_while_shorted = true;
        shorted = on;
    }

    void step(const Steps& pulses) {
        for (int i = 0; i < pulses.count; i++) {
            const int gap = i ? pulses.start_us[i] - pulses.start_us[i - 1] : 2 * PULSE_US;
            if (gap < 2 * PULSE_US || pulses.start_us[i] + PULSE_US >= int(UPDATE_US)) bad_pulses = true;
        }
        const double speed = pulses.count * pulses.direction / per_rad() / UPDATE_S;
        fastest_change = std::max(fastest_change, std::fabs(speed - last_speed_));
        fastest = std::max(fastest, std::fabs(speed));
        last_speed_ = speed;
        steps += pulses.direction * pulses.count;
        const bool powered = motor_on && supply_v > 8;
        if (!powered) {
            true_rad += fall_rad_s * UPDATE_S;
        } else {
            if (!was_powered_) grip();
            true_rad = (steps - offset_) / per_rad();
            while (true_rad > wall_above) slip(-1);
            while (true_rad < wall_below) slip(1);
        }
        was_powered_ = powered;
    }

    Readings read() const {
        Readings readings;
        readings.switch_pressed = built.pressed_side * (true_rad - built.edge_rad) > 0;
        readings.supply_v = float(supply_v);
        if (sensor) {
            const double turns = built.output_direction * (true_rad - slack_rad / 2) / 6.283185307179586 + 3.3;
            readings.output_counts = int(std::lround(turns * OUTPUT_COUNTS)) % OUTPUT_COUNTS;
        }
        return readings;
    }

private:
    static constexpr int CYCLE = 64;  // 4 full steps of 16
    double per_rad() const { return built.direction * double(built.gear_ratio) * built.steps_per_turn / 6.283185307179586; }
    void grip() {  // the motor jumps to the nearest place that fits the driver's step
        offset_ = std::round((steps - true_rad * per_rad()) / CYCLE) * CYCLE;
    }
    void slip(int way) {  // way: of the joint
        offset_ -= way * built.direction * CYCLE;
        true_rad = (steps - offset_) / per_rad();
        slips++;
    }
    double offset_ = 0;
    double last_speed_ = 0;
    bool was_powered_ = false;
};
