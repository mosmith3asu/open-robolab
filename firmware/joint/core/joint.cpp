#include "joint.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

static constexpr double TWO_PI = 6.283185307179586;
static constexpr int STEADY_READINGS = 2;     // equal readings before a change of the switch counts
static constexpr int SETTLE_TIME = 40;        // updates to stand still, 0.2 s
static constexpr int RELAY_TIME = 10;         // updates, 50 ms, for the relay to open
static constexpr int LOW_SUPPLY_TIME = 3;     // updates, 15 ms
static constexpr int NO_OUTPUT_TIME = 20;     // updates, 0.1 s
static constexpr float DELAY_S = 0.01f;       // from planning a step to seeing it at the output
static constexpr float LARGEST_ZERO_SHIFT_RAD = 0.35f;
static constexpr float ROUNDING_RAD = 1e-5f;

const char* name_of(State state) {
    switch (state) {
        case State::OFF: return "off";
        case State::ON: return "on";
        case State::HOMING: return "homing";
        case State::READY: return "ready";
        case State::FAULT: return "fault";
    }
    return "?";
}

static float half_turn(float angle_rad) { return float(std::remainder(double(angle_rad), TWO_PI)); }

Joint::Joint(const JointConfig& config, Outside& outside, const Calibration& calibration)
    : config_(config), outside_(outside), calibration_(calibration), min_rad_(config.min_rad),
      max_rad_(config.max_rad), speed_limit_(config.max_speed_rad_s), edge_shift_rad_(NAN) {
    release();
}

double Joint::steps_per_rad() const {
    return double(config_.direction) * double(config_.gear_ratio) * config_.steps_per_turn / TWO_PI;
}

void Joint::enter(State state, const char* reason) {
    state_ = state;
    reason_ = reason;
    snprintf(text_, sizeof text_, "%s: %s", name_of(state), reason);
    outside_.say(text_);
}

// The motor stops and goes on holding. Only `release` lets go.
void Joint::fail(const char* reason) {
    if (state_ == State::FAULT) return;  // the first cause is the useful one
    stopping_ = true;
    enter(State::FAULT, reason);
}

void Joint::release() {
    outside_.enable_driver(false);  // first, because the driver must never work into shorted windings
    outside_.free_windings(false);
    motor_on_ = false;
    switching_ = 0;
    stand_still();
}

void Joint::stand_still() {
    stopping_ = false;
    speed_ = goal_speed_ = previous_goal_speed_ = 0;
    new_for_ = 0;
    goal_rad_ = position_rad();
}

// ---- Requests ----

const char* Joint::set_limits(float min_rad, float max_rad) {
    if (state_ != State::OFF && state_ != State::ON) return "limits can only change before homing";
    if (!std::isfinite(min_rad) || !std::isfinite(max_rad) || min_rad >= max_rad) return "not a range";
    if (min_rad < config_.min_rad - ROUNDING_RAD || max_rad > config_.max_rad + ROUNDING_RAD)
        return "wider than the limits built into the firmware";
    min_rad_ = std::max(min_rad, config_.min_rad);
    max_rad_ = std::min(max_rad, config_.max_rad);
    limits_set_ = true;
    return nullptr;
}

const char* Joint::set_speed(float speed_rad_s) {
    if (!(speed_rad_s >= 0.01f && speed_rad_s <= config_.max_speed_rad_s + ROUNDING_RAD))
        return "must be 0.01 rad/s to the joint's full speed";
    speed_limit_ = std::min(speed_rad_s, config_.max_speed_rad_s);
    return nullptr;
}

const char* Joint::set_watch(bool on) {
    if (on && !watch_) compare_from_here();
    watch_ = on;
    return nullptr;
}

const char* Joint::switch_on() {
    if (state_ != State::OFF) return "only possible when off";
    if (switching_ > 0) return "already switching on";
    if (readings_.supply_v < config_.lowest_supply_v) return "the motor has no power. Check the emergency stop";
    outside_.free_windings(true);
    switching_ = RELAY_TIME + SETTLE_TIME;
    reason_ = "switching on";
    return nullptr;
}

const char* Joint::switch_off() {
    release();
    if (state_ != State::FAULT) enter(State::OFF, "switched off");
    return nullptr;
}

const char* Joint::clear_fault() {
    if (state_ != State::FAULT) return "there is no fault";
    release();
    enter(State::OFF, "fault cleared");
    return nullptr;
}

const char* Joint::home() {
    if (state_ != State::ON && state_ != State::READY) return "switch on first";
    if (!limits_set_) return "send the limits first";
    if (stopping_ || speed_ != 0) return "still moving";
    was_ready_ = state_ == State::READY;
    lost_steps_ = false;
    compare_from_here();
    enter(State::HOMING, "looking for the switch");
    if (pressed_) seek(Homing::LEAVE, -config_.pressed_side, config_.homing_speed_rad_s);
    else seek(Homing::ENTER, config_.pressed_side, config_.homing_speed_rad_s);
    return nullptr;
}

const char* Joint::target(float position_rad, float velocity_rad_s) {
    if (state_ != State::READY) return "not ready";
    if (!std::isfinite(position_rad) || !std::isfinite(velocity_rad_s)) return "not a number";
    if (position_rad < min_rad_ - ROUNDING_RAD || position_rad > max_rad_ + ROUNDING_RAD)
        return "outside the position limits";
    if (std::fabs(velocity_rad_s) > config_.max_speed_rad_s + ROUNDING_RAD) return "above the speed limit";
    previous_goal_speed_ = new_for_ > 0 ? goal_speed_ : 0.0f;
    goal_rad_ = std::clamp(position_rad, min_rad_, max_rad_);
    goal_speed_ = velocity_rad_s;
    new_for_ = 2;  // one more than needed, in case the next one is a little late
    return nullptr;
}

const char* Joint::zero_here() {
    if (state_ != State::READY) return "home first";
    if (speed_ != 0) return "still moving";
    if (std::fabs(position_rad()) > LARGEST_ZERO_SHIFT_RAD)
        return "too far from the expected zero. Check edge_rad in config.h";
    calibration_.edge_rad = float((edge_steps_ - at_steps_) / steps_per_rad());
    calibration_.output_at_zero = std::max(readings_.output_counts, 0);
    calibration_.valid = true;
    zero_steps_ = at_steps_;
    goal_rad_ = 0;
    compare_from_here();
    reason_ = "ready";
    outside_.save(calibration_);
    return nullptr;
}

// ---- Readings ----

float Joint::output_from(int counts) const {
    return half_turn(float(config_.output_direction * counts) * float(TWO_PI) / OUTPUT_COUNTS);
}

float Joint::output_rad() const {
    if (readings_.output_counts < 0) return NAN;
    return output_from(readings_.output_counts - calibration_.output_at_zero);
}

float Joint::apart_rad() const {
    if (readings_.output_counts < 0) return NAN;
    const float expected = position_rad() - speed_ * DELAY_S + output_offset_;
    return half_turn(output_from(readings_.output_counts) - expected);
}

void Joint::compare_from_here() {
    output_offset_ = readings_.output_counts < 0 ? 0 : half_turn(output_from(readings_.output_counts) - position_rad());
    apart_s_ = 0;
}

void Joint::read(const Readings& readings) {
    readings_ = readings;
    if (readings.switch_pressed != last_pressed_) {
        last_pressed_ = readings.switch_pressed;
        same_ = 0;
        first_change_ = at_steps_;
    }
    if (++same_ >= STEADY_READINGS) pressed_ = last_pressed_;
}

// Without this, the motor would grip again when the emergency stop is released, in a wrong position.
void Joint::check_supply() {
    low_supply_ = readings_.supply_v < config_.lowest_supply_v ? low_supply_ + 1 : 0;
    if (low_supply_ < LOW_SUPPLY_TIME || (!motor_on_ && switching_ == 0)) return;
    release();
    if (state_ != State::FAULT) enter(State::FAULT, "the motor lost its power");
    else reason_ = "the motor lost its power";
}

void Joint::check_output() {
    if (readings_.output_counts >= 0) {
        if (!output_seen_ || no_output_ >= NO_OUTPUT_TIME) compare_from_here();
        output_seen_ = true;
        no_output_ = 0;
    } else if (no_output_ < NO_OUTPUT_TIME) {
        no_output_++;
    }
    if (!watch_ || !output_seen_ || stopping_ || (state_ != State::HOMING && state_ != State::READY)) return;
    if (no_output_ == NO_OUTPUT_TIME) {
        fail("the output sensor stopped answering");
        return;
    }
    if (readings_.output_counts < 0) return;
    apart_s_ = std::fabs(apart_rad()) > config_.lost_steps_rad ? apart_s_ + UPDATE_S : 0.0f;
    if (apart_s_ < config_.lost_steps_s) return;
    lost_steps_ = stopping_ = true;  // no fault, because clearing one would release the joint
    enter(State::ON, "lost steps or blocked. It holds, and needs homing");
}

void Joint::step_switching_on() {
    switching_--;
    if (switching_ == SETTLE_TIME) {
        outside_.enable_driver(true);
        motor_on_ = true;
    } else if (switching_ == 0) {
        lost_steps_ = false;
        enter(State::ON, "holding, position unknown");
    }
}

void Joint::update(const Readings& readings) {
    read(readings);
    check_supply();
    check_output();
    if (switching_ > 0) step_switching_on();
    if (state_ == State::HOMING) step_homing();
    if (motor_on_) move();
}

// ---- Homing ----

// The switch is pressed over half of the range. The edge is always found while leaving the pressed half, so
// that the switch's own play and the slack in the gears act the same way each time.
void Joint::seek(Homing phase, int direction, float speed_rad_s) {
    homing_ = phase;
    phase_start_rad_ = position_rad();
    homing_speed_ = speed_rad_s;
    goal_rad_ = position_rad() + float(direction) * 2 * (config_.max_rad - config_.min_rad);  // the switch ends it
    goal_speed_ = previous_goal_speed_ = 0;
    new_for_ = 0;
}

void Joint::step_homing() {
    const float moved = std::fabs(position_rad() - phase_start_rad_);
    const float range = config_.max_rad - config_.min_rad;
    switch (homing_) {
        case Homing::LEAVE:
            if (!pressed_) seek(Homing::ENTER, config_.pressed_side, config_.homing_speed_rad_s);
            else if (moved > range) fail("the switch never opened");
            break;
        case Homing::ENTER:
            if (pressed_ && std::fabs((at_steps_ - first_change_) / steps_per_rad()) > config_.edge_margin_rad)
                seek(Homing::FIND_EDGE, -config_.pressed_side, config_.edge_speed_rad_s);
            else if (moved > range) fail("the switch never closed");
            break;
        case Homing::FIND_EDGE:
            if (!pressed_) {
                edge_steps_ = first_change_;
                stopping_ = true;
                homing_ = Homing::STOP;
                wait_ = SETTLE_TIME;
            } else if (moved > 4 * config_.edge_margin_rad) {
                fail("the switch didn't open again where it closed");
            }
            break;
        case Homing::STOP:
            if (wait_-- == 0) finish_homing();
            break;
    }
}

void Joint::finish_homing() {
    const float edge_rad = calibration_.valid ? calibration_.edge_rad : config_.edge_rad;
    const double zero = edge_steps_ - edge_rad * steps_per_rad();
    // How far the edge seems to have moved since the homing before. It shows how well the switch repeats, or
    // how many steps were lost in between.
    edge_shift_rad_ = was_ready_ ? float((zero - zero_steps_) / steps_per_rad()) : NAN;
    zero_steps_ = zero;
    goal_rad_ = position_rad();
    compare_from_here();
    enter(State::READY, calibration_.valid ? "ready" : "ready, but not calibrated");
}

// ---- Motion ----

// The speed for the next update. The first part has the same rules as the simulated arm, `PhysicsArm._plan`:
// on its own the joint ramps up and stops at the target, and while new targets keep coming, their speeds set
// the pace. The second part keeps the motor from slipping.
float Joint::planned_speed() {
    const float slow_change = config_.max_speed_rad_s / config_.ramp_time_s;   // rad/s^2
    const float quick_change = config_.max_speed_rad_s / config_.stop_time_s;
    const float here = position_rad();
    float speed = 0;
    if (!stopping_) {
        const float distance = goal_rad_ - here;
        const float way = distance < 0 ? -1.0f : 1.0f, left = std::fabs(distance);
        float passing = 0, paced = 0;
        if (new_for_ > 0) {
            passing = std::max(0.0f, way * goal_speed_);
            paced = std::max(passing, way * previous_goal_speed_);
        }
        const float limit = state_ == State::HOMING ? std::min(homing_speed_, speed_limit_) : speed_limit_;
        speed = way * std::min({limit, left / UPDATE_S, std::max(paced, std::sqrt(passing * passing + 2 * slow_change * left)),
                                std::max(paced, way * speed_) + slow_change * UPDATE_S});
    }
    if (new_for_ > 0) new_for_--;
    if (state_ == State::READY) {  // always able to stop inside the limits, whatever speed a target asks for
        const auto most = [&](float room) { return room <= 0 ? 0.0f : std::sqrt(1.8f * quick_change * room); };
        speed = std::clamp(speed, -most(here - min_rad_), most(max_rad_ - here));
    }
    return std::clamp(speed, speed_ - quick_change * UPDATE_S, speed_ + quick_change * UPDATE_S);
}

void Joint::move() {
    speed_ = planned_speed();
    const double from = at_steps_;
    if (speed_ != 0) at_steps_ += speed_ * UPDATE_S * steps_per_rad();
    if (stopping_ && speed_ == 0) stand_still();
    if (!stopping_ && std::fabs(goal_rad_ - position_rad()) < 1e-6f && std::fabs(speed_) < 1e-3f) speed_ = 0;
    if (!make_steps(from, at_steps_, last_direction_, steps_)) {
        at_steps_ = from;
        steps_.count = 0;
        speed_ = 0;
        fail("too many steps for one update. Check config.h");
    }
    last_direction_ = steps_.direction;
    outside_.step(steps_);
}
