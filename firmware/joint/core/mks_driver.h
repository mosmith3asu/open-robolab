// The messages of the motor driver (MKS SERVO42D and SERVO57D, CAN versions). Nothing else in the
// firmware knows them, so another driver needs only another version of this file and its .cpp.
//
// Sources: the maker's CAN manual V1.0.5 and RS-485 manual V1.0.6, linked in docs/driver-choice.md.
#pragma once

#include <cstdint>

namespace mks {

constexpr int COUNTS_PER_TURN = 0x4000;      // of the motor
constexpr int32_t MAX_AXIS = 0x7FFFFF;       // the largest position the driver takes, in counts
constexpr int MAX_SPEED_RPM = 3000;
constexpr uint32_t NEW_DRIVER_BIT_RATE = 500000;

struct Frame {
    uint16_t id = 0;
    uint8_t length = 0;
    uint8_t data[8] = {};
};

enum Code : uint8_t {
    READ_POSITION = 0x31,      // counts since the driver started. Moves use the same scale
    READ_INPUTS = 0x34,
    READ_RAW_POSITION = 0x35,  // its lowest 14 bits are the magnet's angle. Needs driver firmware V1.0.6
    READ_PROTECTION = 0x3E,
    SET_WORK_MODE = 0x82,
    SET_CURRENT = 0x83,
    SET_MICROSTEPS = 0x84,
    SET_PROTECTION = 0x88,
    SET_BIT_RATE = 0x8A,
    SET_REPLIES = 0x8C,
    ENABLE = 0xF3,
    MOVE_TO = 0xF5,
};

// Any message: the code, its values, and the check byte added at the end. At most 7 bytes.
Frame message(uint16_t id, const uint8_t* bytes, int count);

Frame ask(uint16_t id, Code code);
Frame set_work_mode(uint16_t id);  // follow messages, with the current matched to the load
Frame set_current(uint16_t id, uint16_t current_ma);
Frame set_microsteps(uint16_t id);
Frame set_protection_off(uint16_t id);  // with it on, a blocked motor is released and the arm drops
Frame set_replies(uint16_t id);         // answer each message, but send nothing unasked
Frame set_bit_rate_1m(uint16_t id);
Frame enable(uint16_t id, bool on);

// Replaces the move in progress. ramp 0 changes speed at once, 1 is the slowest ramp, 255 the fastest.
Frame move_to(uint16_t id, int32_t axis_counts, uint16_t speed_rpm, uint8_t ramp);
Frame stop(uint16_t id, uint8_t ramp);

struct Reply {
    bool valid = false;  // right driver, length and check byte
    uint8_t code = 0;
    int64_t value = 0;   // a position in counts, or the one byte that the other replies carry
};
Reply read_reply(const Frame& frame, uint16_t id);

}  // namespace mks
