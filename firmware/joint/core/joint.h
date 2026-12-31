// Moves one joint: switching on, homing, following targets, and what to do when something goes wrong.
//
// It has no clock and no wires of its own. The caller runs `update` 200 times a second with fresh readings,
// so the same code runs on the control board and in the tests.
//
// The driver reports nothing. The joint's position is counted from the steps sent, which is wrong as soon as
// the motor slips. Only the output sensor, if there is one, can notice that.
#pragma once

#include <cstdint>

#include "config.h"
#include "steps.h"

constexpr int OUTPUT_COUNTS = 4096;  // per turn, of the AS5600

enum class State { OFF, ON, HOMING, READY, FAULT };
const char* name_of(State state);

// Measured once per joint with `zero`, and kept by the control board.
struct Calibration {
    bool valid = false;
    float edge_rad = 0.0f;       // where the home switch changes
    int32_t output_at_zero = 0;  // the output sensor with the joint at 0
};

struct Readings {
    bool switch_pressed = false;
    int output_counts = -1;      // 0 to 4095, or -1 without an answer from the sensor
    float supply_v = 0;          // of the motor
};

class Outside {  // what the joint needs from the board it runs on
public:
    virtual ~Outside() = default;
    virtual void enable_driver(bool on) = 0;     // off: no current in the motor
    virtual void free_windings(bool on) = 0;     // off: a relay shorts them, so that a load sinks slowly
    virtual void step(const Steps& steps) = 0;   // the pulses for one update, also if there are none
    virtual void save(const Calibration& calibration) = 0;
    virtual void say(const char* text) = 0;      // one line for a person
};

class Joint {
public:
    Joint(const JointConfig& config, Outside& outside, const Calibration& calibration);

    void update(const Readings& readings);  // 200 times a second

    // Requests. Each returns nullptr if accepted, or the reason why not.
    const char* set_limits(float min_rad, float max_rad);
    const char* set_speed(float speed_rad_s);  // slower than the joint's full speed, for first tries
    const char* set_watch(bool on);            // whether the output sensor may stop the joint
    const char* switch_on();
    const char* switch_off();
    const char* home();
    const char* clear_fault();
    const char* target(float position_rad, float velocity_rad_s);
    const char* zero_here();                   // the joint is at 0 now

    State state() const { return state_; }
    const char* reason() const { return reason_; }
    bool position_known() const { return state_ == State::READY; }
    float position_rad() const { return float((at_steps_ - zero_steps_) / steps_per_rad()); }
    float velocity_rad_s() const { return speed_; }
    bool lost_steps() const { return lost_steps_; }  // since the last homing
    bool motor_on() const { return motor_on_; }
    const Readings& readings() const { return readings_; }
    float output_rad() const;       // the joint's angle by its output sensor, or NAN
    float apart_rad() const;        // output sensor against counted steps, or NAN
    float edge_shift_rad() const { return edge_shift_rad_; }  // see finish_homing
    const Calibration& calibration() const { return calibration_; }
    float min_rad() const { return min_rad_; }
    float max_rad() const { return max_rad_; }
    bool limits_set() const { return limits_set_; }
    float speed_limit_rad_s() const { return speed_limit_; }
    bool watching() const { return watch_; }

private:
    enum class Homing { LEAVE, ENTER, FIND_EDGE, STOP };

    void enter(State state, const char* reason);
    void fail(const char* reason);
    void release();
    double steps_per_rad() const;
    double steps_at(double position_rad) const { return zero_steps_ + position_rad * steps_per_rad(); }
    float output_from(int counts) const;
    void compare_from_here();
    void read(const Readings& readings);
    void check_supply();
    void step_switching_on();
    void stand_still();
    void check_output();
    void step_homing();
    void seek(Homing phase, int direction, float speed_rad_s);
    void finish_homing();
    void move();
    float planned_speed();

    JointConfig config_;
    Outside& outside_;
    Calibration calibration_;

    State state_ = State::OFF;
    const char* reason_ = "started";
    float min_rad_, max_rad_;
    bool limits_set_ = false;
    float speed_limit_;
    bool watch_ = true;
    bool motor_on_ = false;      // the driver is enabled
    int switching_ = 0;          // updates left until switching on is complete

    // Readings
    Readings readings_;
    bool pressed_ = false, last_pressed_ = false;
    int same_ = 0;               // how often in a row the switch gave this value
    double first_change_ = 0;    // where the switch gave a new value for the first time, in steps
    int low_supply_ = 0;         // updates
    int no_output_ = 0;          // updates without an answer from the output sensor
    bool output_seen_ = false;   // it answered at least once
    float output_offset_ = 0;    // output sensor minus counted position, when they last agreed
    float apart_s_ = 0;
    bool lost_steps_ = false;

    // Motion
    double at_steps_ = 0;        // where the pulses have brought the motor, not rounded
    double zero_steps_ = 0;      // the same with the joint at 0
    int last_direction_ = 1;
    float speed_ = 0;            // rad/s, with a sign
    bool stopping_ = false;      // slow down and hold, whatever the goal
    float goal_rad_ = 0, goal_speed_ = 0, previous_goal_speed_ = 0;
    int new_for_ = 0;            // updates for which the last target still counts as new

    Homing homing_ = Homing::LEAVE;
    float homing_speed_ = 0;
    float phase_start_rad_ = 0;
    bool was_ready_ = false;     // when homing started
    int wait_ = 0;
    double edge_steps_ = 0;      // where the last homing found the edge
    float edge_shift_rad_;
    Steps steps_;
    char text_[160];
};
