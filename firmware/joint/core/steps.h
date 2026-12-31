// Turns the motion of one update into step pulses for a step and direction driver, such as the A4988.
#pragma once

#include <cstdint>

#include "config.h"

constexpr int MOST_STEPS = 200;           // in one update. The shoulder's full speed needs 162
constexpr uint16_t PULSE_US = 5;          // the A4988 needs 1
constexpr uint16_t FIRST_US = 10;         // earliest and latest start of a pulse within the update
constexpr uint16_t LAST_US = UPDATE_US - 15;
constexpr uint16_t TURN_AROUND_US = 200;  // earliest after a change of direction, to give that pin time

struct Steps {
    int direction = 1;                    // 1 or -1, at the motor
    int count = 0;
    uint16_t start_us[MOST_STEPS] = {};   // when each pulse starts, from the start of the update
};

// The pulses for moving at constant speed between two positions, both in steps and usually not whole. A pulse
// falls where the position passes the middle between two steps, so slow motion stays even from one update to
// the next. `last_direction` is that of the pulses before. Returns false if there are too many.
bool make_steps(double from, double to, int last_direction, Steps& steps);
