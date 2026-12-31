#include "console.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

Console::Console(Joint& joint, Board& board, const JointConfig& config)
    : joint_(joint), board_(board), config_(config) {}

void Console::take(char letter) {
    if (letter == '\r') return;
    if (letter != '\n') {
        if (length_ < sizeof line_ - 1) line_[length_++] = letter;
        else too_long_ = true;
        return;
    }
    line_[length_] = 0;
    if (too_long_) answer("line", "too long");
    else if (length_ > 0) run(line_);
    length_ = 0;
    too_long_ = false;
}

void Console::answer(const char* command, const char* problem) {
    if (problem) snprintf(text_, sizeof text_, "error %s: %s", command, problem);
    else snprintf(text_, sizeof text_, "ok %s", command);
    board_.say(text_);
}

// Reads up to `most` numbers and returns how many there were, or -1 if something else is in the text
static int read_numbers(const char* text, float* values, int most) {
    int count = 0;
    while (true) {
        while (*text == ' ') text++;
        if (!*text) return count;
        char* end;
        const float value = strtof(text, &end);
        if (end == text || (*end && *end != ' ') || count == most) return -1;
        values[count++] = value;
        text = end;
    }
}

void Console::run(char* line) {
    char* rest = strchr(line, ' ');
    if (rest) *rest++ = 0;
    else rest = line + strlen(line);
    const char* name = line;

    float value[2] = {};
    const int count = read_numbers(rest, value, 2);
    const auto needs = [&](int wanted) { return count == wanted; };
    static const char* const NUMBERS = "wrong numbers. See the README";

    if (!strcmp(name, "target")) {  // answers only if refused, because it comes 200 times a second
        const char* problem = count == 1 || count == 2 ? joint_.target(value[0], value[1]) : NUMBERS;
        if (problem) answer(name, problem);
    } else if (!strcmp(name, "limits")) {
        answer(name, needs(2) ? joint_.set_limits(value[0], value[1]) : NUMBERS);
    } else if (!strcmp(name, "speed")) {
        answer(name, needs(1) ? joint_.set_speed(value[0]) : NUMBERS);
    } else if (!strcmp(name, "watch")) {
        answer(name, needs(1) && (value[0] == 0 || value[0] == 1) ? joint_.set_watch(value[0] == 1) : NUMBERS);
    } else if (!strcmp(name, "stream")) {
        const bool fits = needs(1) && value[0] >= 0 && value[0] <= UPDATE_RATE_HZ;
        if (fits) stream_every_ = value[0] < 1 ? 0 : unsigned(UPDATE_RATE_HZ / value[0]);
        answer(name, fits ? nullptr : NUMBERS);
    } else if (count != 0) {
        answer(name, "unknown, or takes no numbers. See the README");
    } else if (!strcmp(name, "on")) {
        answer(name, joint_.switch_on());
    } else if (!strcmp(name, "off")) {
        answer(name, joint_.switch_off());
    } else if (!strcmp(name, "home")) {
        answer(name, joint_.home());
    } else if (!strcmp(name, "clear")) {
        answer(name, joint_.clear_fault());
    } else if (!strcmp(name, "zero")) {
        answer(name, joint_.zero_here());
    } else if (!strcmp(name, "state")) {
        send_state();
    } else if (!strcmp(name, "info")) {
        send_info();
    } else if (!strcmp(name, "hang")) {
        answer(name, nullptr);
        board_.hang();
    } else {
        answer(name, "unknown. See the README");
    }
}

void Console::send_state() {
    // output_rad is the joint's angle by its own sensor, which also sees the slack in the gears
    snprintf(text_, sizeof text_,
             "state time_ms=%lu state=%s known=%d position_rad=%.5f velocity_rad_s=%.4f output_rad=%.4f "
             "apart_rad=%.4f lost_steps=%d motor=%d switch=%d supply_v=%.2f reason=%s",
             (unsigned long)time_ms_, name_of(joint_.state()), joint_.position_known(), double(joint_.position_rad()),
             double(joint_.velocity_rad_s()), double(joint_.output_rad()), double(joint_.apart_rad()),
             joint_.lost_steps(), joint_.motor_on(), joint_.readings().switch_pressed,
             double(joint_.readings().supply_v), joint_.reason());
    board_.say(text_);
}

void Console::send_info() {
    const Calibration& calibration = joint_.calibration();
    snprintf(text_, sizeof text_,
             "info version=2 gear_ratio=%.3f min_rad=%.4f max_rad=%.4f limits_set=%d full_speed_rad_s=%.3f "
             "speed_limit_rad_s=%.3f watch=%d calibrated=%d edge_rad=%.5f edge_shift_rad=%.5f",
             double(config_.gear_ratio), double(joint_.min_rad()), double(joint_.max_rad()), joint_.limits_set(),
             double(config_.max_speed_rad_s), double(joint_.speed_limit_rad_s()), joint_.watching(), calibration.valid,
             double(calibration.valid ? calibration.edge_rad : config_.edge_rad), double(joint_.edge_shift_rad()));
    board_.say(text_);
}

void Console::update(uint32_t time_ms) {
    time_ms_ = time_ms;
    tick_++;
    if (stream_every_ > 0 && tick_ % stream_every_ == 0) send_state();
}
