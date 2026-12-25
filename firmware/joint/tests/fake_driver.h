// Stands in for the motor driver, motor, gears and home switch, as the manuals describe them.
//
// Made up, because nobody has measured it: how the driver speeds up inside a move, and that a new move
// takes over at once. So passing tests say nothing about how smoothly a real driver moves.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

#include "config.h"
#include "mks_driver.h"

class FakeDriver {
public:
    JointConfig joint;              // how the real joint is built. It may differ from the firmware's settings
    bool connected = true;
    bool at_1m = true;
    double true_rad = 0.4;          // where the joint really is
    double magnet_offset = 5000;    // the raw count with the joint at 0
    double counts_at_start = 0;     // the raw count when the driver started
    double wall_above = 10, wall_below = -10;  // something that blocks the joint
    double push = 0;                // rad/s that the load moves a released joint
    bool enabled = false, protection = true, released = false;
    bool answers_raw = true;
    uint8_t refuses = 0;            // code of a setting that it won't accept
    int moves = 0;
    std::vector<uint8_t> log;       // codes received

    FakeDriver() { restart(); }
    void restart() {
        counts_at_start = raw();
        moving_ = enabled = false;
        rpm_ = 0;
    }
    double raw() const { return magnet_offset + joint.direction * true_rad * per_rad(); }
    double counts() const { return raw() - counts_at_start; }
    bool pressed() const { return joint.pressed_side * (true_rad - joint.edge_rad) > 0; }

    // Returns the replies to one message.
    std::vector<mks::Frame> take(const mks::Frame& frame, bool bus_at_1m = true) {
        std::vector<mks::Frame> replies;
        if (!connected || bus_at_1m != at_1m || frame.id != joint.driver_id || frame.length < 2) return replies;
        unsigned sum = frame.id;
        for (int i = 0; i < frame.length - 1; i++) sum += frame.data[i];
        if ((sum & 0xFF) != frame.data[frame.length - 1]) return replies;
        const uint8_t code = frame.data[0];
        log.push_back(code);
        const auto status = [&](uint8_t value) {
            const uint8_t bytes[] = {code, value};
            replies.push_back(mks::message(frame.id, bytes, 2));
        };
        const auto position = [&](double value) {
            const int64_t whole = int64_t(std::floor(value));
            uint8_t bytes[7] = {code};
            for (int i = 0; i < 6; i++) bytes[1 + i] = uint8_t(whole >> (8 * (5 - i)));
            replies.push_back(mks::message(frame.id, bytes, 7));
        };
        if (code == refuses) {
            status(0);
            return replies;
        }
        switch (code) {
            case mks::READ_POSITION: position(counts()); break;
            case mks::READ_RAW_POSITION: if (answers_raw) position(raw()); break;
            case mks::READ_INPUTS: {
                const int level = pressed() ? joint.switch_pressed_level : !joint.switch_pressed_level;
                status(uint8_t(level << joint.switch_bit));
                break;
            }
            case mks::READ_PROTECTION: status(released); break;
            case mks::SET_PROTECTION: protection = frame.data[1]; status(1); break;
            case mks::SET_BIT_RATE: status(1); at_1m = frame.data[1] == 3; break;
            case mks::ENABLE:
                enabled = frame.data[1];
                moving_ = false;
                rpm_ = 0;
                status(1);
                break;
            case mks::MOVE_TO: {
                if (!enabled) { status(0); break; }
                moves++;
                speed_ = frame.data[1] * 256 + frame.data[2];
                ramp_ = frame.data[3];
                axis_ = int8_t(frame.data[4]) * 65536 + frame.data[5] * 256 + frame.data[6];
                moving_ = true;
                status(1);
                break;
            }
            default: status(1);
        }
        return replies;
    }

    void step(double step_s) {
        double moved = 0;  // counts
        if (!enabled) {
            true_rad += push * step_s;
        } else if (moving_) {
            const double left = axis_ - counts();
            const double per_s = mks::COUNTS_PER_TURN / 60.0;                        // counts per s and rpm
            const double change = ramp_ ? step_s / ((256 - ramp_) * 50e-6) : 1e9;    // rpm, from the manual
            double wanted = speed_ == 0 ? 0 : std::copysign(double(speed_), left);
            if (ramp_ && speed_) {
                const double rate = change / step_s;
                wanted = std::copysign(std::min(double(speed_), std::sqrt(2 * rate * std::fabs(left) / per_s)), left);
            }
            rpm_ += std::clamp(wanted - rpm_, -change, change);
            moved = rpm_ * per_s * step_s;
            if (speed_ && moved * left >= 0 && std::fabs(moved) >= std::fabs(left)) {
                moved = left;
                rpm_ = 0;
            }
        }
        const double before = true_rad;
        true_rad += moved / (joint.direction * per_rad());
        if (true_rad > wall_above) true_rad = std::max(wall_above, std::min(before, true_rad));
        if (true_rad < wall_below) true_rad = std::min(wall_below, std::max(before, true_rad));
    }

private:
    double per_rad() const { return joint.gear_ratio * mks::COUNTS_PER_TURN / 6.283185307179586; }
    bool moving_ = false;
    double rpm_ = 0;
    int speed_ = 0, ramp_ = 0;
    double axis_ = 0;
};
