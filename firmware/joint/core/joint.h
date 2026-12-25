// Moves one joint: switching on, homing, following targets, and what to do when something goes wrong.
//
// It has no clock and no wires of its own. The caller runs `update` 200 times a second and passes on the
// driver's replies, so the same code runs on the control board and in the tests.
#pragma once

#include <cstdint>

#include "config.h"
#include "mks_driver.h"

enum class State { OFF, ON, HOMING, READY, FAULT };
const char* name_of(State state);

// Measured once per joint with `zero`, and kept by the control board.
struct Calibration {
    bool valid = false;
    int32_t magnet_at_zero = 0;  // the magnet's angle with the joint at 0, in counts from 0 to 16383
    float edge_rad = 0.0f;       // where the home switch changes
    int32_t output_at_zero = 0;  // the test joint's output sensor with the joint at 0
};

class Outside {  // what the joint needs from the board it runs on
public:
    virtual ~Outside() = default;
    virtual void send(const mks::Frame& frame) = 0;
    virtual void save(const Calibration& calibration) = 0;
    virtual void say(const char* text) = 0;  // one line for a person
};

class Joint {
public:
    Joint(const JointConfig& config, Outside& outside, const Calibration& calibration);

    void update();                          // 200 times a second
    void receive(const mks::Frame& frame);  // every message from the bus

    // Requests. Each returns nullptr if accepted, or the reason why not.
    const char* set_limits(float min_rad, float max_rad);
    const char* set_current(int current_ma);
    const char* set_ramp(int ramp);
    const char* switch_on();
    const char* switch_off();
    const char* home();
    const char* clear_fault();
    const char* resume();  // after a blocked joint
    const char* target(float position_rad, float velocity_rad_s);
    const char* zero_here(int output_counts);  // the joint is at 0 now. -1 without an output sensor
    const char* mute(int duration_ms);  // test: send the driver nothing for a while
    const char* pass_on(const mks::Frame& frame);  // test: any message, only while switched off
    void fail(const char* reason);

    State state() const { return state_; }
    const char* reason() const { return reason_; }
    bool position_known() const { return state_ == State::READY; }
    float position_rad() const { return to_rad(counts_); }  // from the start of homing if not known
    float velocity_rad_s() const { return velocity_rad_s_; }
    float planned_rad() const { return plan_rad_; }
    bool blocked() const { return blocked_; }
    bool driver_answers() const { return missed_ == 0 && heard_; }
    bool switch_pressed() const { return pressed_; }
    int inputs() const { return inputs_; }
    int64_t counts() const { return counts_; }
    float edge_error_rad() const { return edge_error_rad_; }  // switch against magnet at the last homing
    float last_edge_rad() const { return to_rad(edge_counts_); }
    const Calibration& calibration() const { return calibration_; }
    unsigned bad_frames() const { return bad_frames_; }
    unsigned refused_moves() const { return refused_moves_; }
    float min_rad() const { return min_rad_; }
    float max_rad() const { return max_rad_; }
    bool limits_set() const { return limits_set_; }
    int current_ma() const { return current_ma_; }
    int ramp() const { return ramp_; }

private:
    enum class Homing { LEAVE, ENTER, FIND_EDGE, STOP, READ_MAGNET };

    void enter(State state, const char* reason);
    void read_position();
    void ask_driver();
    float to_rad(int64_t counts) const;
    int64_t to_counts(float position_rad) const;
    void step_setup();
    void step_switch_off();
    void step_homing();
    void seek(Homing phase, int direction, float speed_rad_s);
    void finish_homing();
    void plan();
    void hold_here();
    void check_blocked();
    void send_move();
    void end_mute();
    double counts_per_rad() const;
    float acceleration() const { return config_.max_speed_rad_s / config_.ramp_time_s; }

    JointConfig config_;
    Outside& outside_;
    Calibration calibration_;

    State state_ = State::OFF;
    const char* reason_ = "started";
    float min_rad_, max_rad_;
    bool limits_set_ = false;
    int current_ma_;
    int ramp_;

    // Readings
    int64_t counts_ = 0, previous_counts_ = 0;
    double zero_counts_ = 0;     // the driver's count with the joint at 0
    float velocity_rad_s_ = 0;
    bool heard_ = false;         // a position arrived at least once
    bool fresh_ = false;         // a position arrived since the last update
    int missed_ = 0;
    int inputs_ = -1;
    bool pressed_ = false;
    int same_inputs_ = 0;        // how often in a row the switch gave this value
    bool switch_level_ = false;  // the newest reading, which may still bounce
    int64_t raw_counts_ = 0;
    bool raw_fresh_ = false;     // the raw position arrived since it was asked for
    double raw_offset_ = 0;      // raw position minus position, the same until the driver restarts
    unsigned bad_frames_ = 0, refused_moves_ = 0;
    unsigned tick_ = 0;

    // Switching on and off
    int setup_step_ = -1;        // -1 when not switching on
    int off_tries_ = 0;          // above 0 while the driver hasn't confirmed
    int wait_ = 0;               // updates
    int tries_ = 0;
    int acknowledged_ = -1;      // the status in the reply to waiting_for_
    uint8_t waiting_for_ = 0;
    int stops_left_ = 0;         // stop messages to send in a fault

    // Motion
    bool moving_ = false;        // the driver may be sent moves
    float plan_rad_ = 0, plan_speed_ = 0;  // the speed has a sign
    float goal_rad_ = 0, goal_speed_ = 0, previous_goal_speed_ = 0;
    float speed_limit_;
    int new_for_ = 0;            // updates for which the last target still counts as new
    float behind_s_ = 0;
    bool blocked_ = false;

    Homing homing_ = Homing::LEAVE;
    int64_t edge_counts_ = 0;    // where the last homing found the edge
    int64_t first_change_ = 0;   // where the switch gave a new value for the first time
    float phase_start_rad_ = 0;
    float edge_error_rad_ = 0;
    int mute_left_ = 0;
    bool mute_ends_ = false;     // waits for the first reading after it
    int64_t mute_start_ = 0, mute_target_ = 0, last_axis_ = 0;
    char text_[160];
};
