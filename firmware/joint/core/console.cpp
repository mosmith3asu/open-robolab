#include "console.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

static constexpr int OUTPUT_COUNTS = 4096;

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

// The bytes of a driver message in hex, such as "31". The check byte is added here.
static bool read_message(const char* text, uint16_t id, mks::Frame& frame) {
    uint8_t bytes[7] = {};
    int count = 0;
    while (true) {
        while (*text == ' ') text++;
        if (!*text) break;
        char* end;
        const long value = strtol(text, &end, 16);
        if (end == text || (*end && *end != ' ') || value < 0 || value > 255 || count == 7) return false;
        bytes[count++] = uint8_t(value);
        text = end;
    }
    if (count == 0) return false;
    frame = mks::message(id, bytes, count);
    return true;
}

void Console::run(char* line) {
    char* rest = strchr(line, ' ');
    if (rest) *rest++ = 0;
    else rest = line + strlen(line);
    const char* name = line;

    if (!strcmp(name, "raw")) {
        mks::Frame frame;
        if (!read_message(rest, config_.driver_id, frame)) return answer(name, "needs 1 to 7 bytes in hex");
        show_for_ = UPDATE_RATE_HZ / 2;
        show_code_ = frame.data[0];
        const char* problem = joint_.pass_on(frame);
        return answer(name, problem);
    }

    float value[2] = {};
    const int count = read_numbers(rest, value, 2);
    const auto needs = [&](int wanted) { return count == wanted; };
    static const char* const NUMBERS = "wrong numbers. See the README";

    if (!strcmp(name, "target")) {  // answers only if refused, because it comes 200 times a second
        const char* problem = count == 1 || count == 2 ? joint_.target(value[0], value[1]) : NUMBERS;
        if (problem) answer(name, problem);
    } else if (!strcmp(name, "limits")) {
        answer(name, needs(2) ? joint_.set_limits(value[0], value[1]) : NUMBERS);
    } else if (!strcmp(name, "current")) {
        answer(name, needs(1) && std::isfinite(value[0]) && std::fabs(value[0]) < 1e5f
                         ? joint_.set_current(int(value[0])) : NUMBERS);
    } else if (!strcmp(name, "ramp")) {
        answer(name, needs(1) && value[0] >= 0 && value[0] <= 255 ? joint_.set_ramp(int(value[0])) : NUMBERS);
    } else if (!strcmp(name, "mute")) {
        answer(name, needs(1) && value[0] >= 0 && value[0] < 1e5f ? joint_.mute(int(value[0])) : NUMBERS);
    } else if (!strcmp(name, "stream")) {
        const bool fits = needs(1) && value[0] >= 0 && value[0] <= UPDATE_RATE_HZ;
        if (fits) stream_every_ = value[0] < 1 ? 0 : unsigned(UPDATE_RATE_HZ / value[0]);
        answer(name, fits ? nullptr : NUMBERS);
    } else if (!strcmp(name, "bus")) {
        const bool fits = needs(1) && (value[0] == 500000 || value[0] == 1000000);
        if (!fits) return answer(name, "must be 500000 or 1000000");
        if (joint_.state() != State::OFF) return answer(name, "switch off first");
        answer(name, board_.set_bus_rate(uint32_t(value[0])) ? nullptr : "the bus didn't start again");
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
    } else if (!strcmp(name, "resume")) {
        answer(name, joint_.resume());
    } else if (!strcmp(name, "zero")) {
        answer(name, joint_.zero_here(board_.output_counts()));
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
    // The joint's angle by its own sensor, which also sees the slack in the gears
    float output_rad = NAN;
    const int output = board_.output_counts();
    if (output >= 0) {
        int from_zero = (output - joint_.calibration().output_at_zero) % OUTPUT_COUNTS;
        if (from_zero >= OUTPUT_COUNTS / 2) from_zero -= OUTPUT_COUNTS;
        if (from_zero < -OUTPUT_COUNTS / 2) from_zero += OUTPUT_COUNTS;
        output_rad = float(config_.output_direction * from_zero) * 6.2831853f / OUTPUT_COUNTS;
    }
    snprintf(text_, sizeof text_,
             "state time_ms=%lu state=%s known=%d position_rad=%.5f velocity_rad_s=%.4f planned_rad=%.5f "
             "output_rad=%.4f blocked=%d switch=%d inputs=%d driver=%d counts=%lld bad=%u refused=%u reason=%s",
             (unsigned long)time_ms_, name_of(joint_.state()), joint_.position_known(), double(joint_.position_rad()),
             double(joint_.velocity_rad_s()), double(joint_.planned_rad()), double(output_rad), joint_.blocked(),
             joint_.switch_pressed(), joint_.inputs(), joint_.driver_answers(), (long long)joint_.counts(),
             joint_.bad_frames(), joint_.refused_moves(), joint_.reason());
    board_.say(text_);
}

void Console::send_info() {
    const Calibration& calibration = joint_.calibration();
    snprintf(text_, sizeof text_,
             "info version=1 gear_ratio=%.3f min_rad=%.4f max_rad=%.4f limits_set=%d max_speed_rad_s=%.3f "
             "current_ma=%d ramp=%d calibrated=%d magnet_at_zero=%ld edge_rad=%.5f last_edge_rad=%.5f "
             "edge_error_rad=%.5f",
             double(config_.gear_ratio), double(joint_.min_rad()), double(joint_.max_rad()), joint_.limits_set(),
             double(config_.max_speed_rad_s), joint_.current_ma(), joint_.ramp(), calibration.valid,
             long(calibration.magnet_at_zero), double(calibration.valid ? calibration.edge_rad : config_.edge_rad),
             double(joint_.last_edge_rad()), double(joint_.edge_error_rad()));
    board_.say(text_);
}

void Console::show(const mks::Frame& frame) {
    if (show_for_ <= 0 || frame.length == 0 || frame.data[0] != show_code_) return;
    int at = snprintf(text_, sizeof text_, "raw");
    for (int i = 0; i < frame.length && i < 8; i++)
        at += snprintf(text_ + at, sizeof text_ - size_t(at), " %02X", frame.data[i]);
    board_.say(text_);
}

void Console::update(uint32_t time_ms) {
    time_ms_ = time_ms;
    tick_++;
    if (show_for_ > 0) show_for_--;
    if (stream_every_ > 0 && tick_ % stream_every_ == 0) send_state();
}
