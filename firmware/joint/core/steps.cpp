#include "steps.h"

#include <algorithm>
#include <cmath>

bool make_steps(double from, double to, int last_direction, Steps& steps) {
    const double first = std::floor(from + 0.5), last = std::floor(to + 0.5);
    const double wanted = std::fabs(last - first);
    steps.count = 0;
    steps.direction = last_direction;
    if (wanted > MOST_STEPS) return false;
    if (wanted == 0) return true;
    steps.count = int(wanted);
    steps.direction = last > first ? 1 : -1;
    const double begin = steps.direction == last_direction ? 0 : TURN_AROUND_US;
    for (int i = 0; i < steps.count; i++) {
        const double edge = first + steps.direction * (i + 0.5);
        const double at_us = begin + (edge - from) / (to - from) * (UPDATE_US - begin);
        steps.start_us[i] = uint16_t(std::clamp(at_us, double(FIRST_US), double(LAST_US)));
    }
    return true;
}
