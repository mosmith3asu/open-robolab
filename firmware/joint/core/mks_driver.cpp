#include "mks_driver.h"

#include <initializer_list>

namespace mks {

static uint8_t check_byte(const Frame& frame, int count) {
    unsigned sum = frame.id;
    for (int i = 0; i < count; i++) sum += frame.data[i];
    return uint8_t(sum & 0xFF);
}

Frame message(uint16_t id, const uint8_t* bytes, int count) {
    Frame frame;
    frame.id = id;
    while (frame.length < count && frame.length < 7) {
        frame.data[frame.length] = bytes[frame.length];
        frame.length++;
    }
    frame.data[frame.length] = check_byte(frame, frame.length);
    frame.length++;
    return frame;
}

static Frame message(uint16_t id, std::initializer_list<uint8_t> bytes) {
    return message(id, bytes.begin(), int(bytes.size()));
}

Frame ask(uint16_t id, Code code) { return message(id, {code}); }
Frame set_work_mode(uint16_t id) { return message(id, {SET_WORK_MODE, 5}); }  // SR_vFOC
Frame set_current(uint16_t id, uint16_t current_ma) {
    return message(id, {SET_CURRENT, uint8_t(current_ma >> 8), uint8_t(current_ma)});
}
Frame set_microsteps(uint16_t id) { return message(id, {SET_MICROSTEPS, 16}); }  // 16 keeps speeds in real rpm
Frame set_protection_off(uint16_t id) { return message(id, {SET_PROTECTION, 0}); }
Frame set_replies(uint16_t id) { return message(id, {SET_REPLIES, 1, 0}); }
Frame set_bit_rate_1m(uint16_t id) { return message(id, {SET_BIT_RATE, 3}); }
Frame enable(uint16_t id, bool on) { return message(id, {ENABLE, uint8_t(on)}); }

Frame move_to(uint16_t id, int32_t axis_counts, uint16_t speed_rpm, uint8_t ramp) {
    const uint32_t axis = uint32_t(axis_counts);
    return message(id, {MOVE_TO, uint8_t(speed_rpm >> 8), uint8_t(speed_rpm), ramp,
                        uint8_t(axis >> 16), uint8_t(axis >> 8), uint8_t(axis)});
}
Frame stop(uint16_t id, uint8_t ramp) { return move_to(id, 0, 0, ramp); }  // speed 0 means stop

Reply read_reply(const Frame& frame, uint16_t id) {
    Reply reply;
    if (frame.id != id || frame.length < 3 || frame.length > 8) return reply;
    if (frame.data[frame.length - 1] != check_byte(frame, frame.length - 1)) return reply;
    reply.code = frame.data[0];
    if (reply.code == READ_POSITION || reply.code == READ_RAW_POSITION) {
        if (frame.length != 8) return reply;
        int64_t value = int8_t(frame.data[1]);  // the sign is in the first byte
        for (int i = 2; i <= 6; i++) value = value * 256 + frame.data[i];
        reply.value = value;
    } else {
        reply.value = frame.data[1];
    }
    reply.valid = true;
    return reply;
}

}  // namespace mks
