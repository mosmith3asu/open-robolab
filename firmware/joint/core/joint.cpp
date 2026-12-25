#include "joint.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

using mks::COUNTS_PER_TURN;

static constexpr double TWO_PI = 6.283185307179586;
static constexpr int ANSWER_TIME = 20;       // updates to wait for the reply to a setting, 0.1 s
static constexpr int TRIES = 3;
static constexpr int STEADY_READINGS = 2;    // equal readings before a change of the switch counts
static constexpr int SETTLE_TIME = 40;       // updates to stand still before reading the magnet, 0.2 s
static constexpr float LARGEST_ZERO_SHIFT_RAD = 0.35f;
static constexpr float LARGEST_EDGE_ERROR_TURNS = 0.25f;  // of the motor. At 0.5 the turn would be ambiguous
static constexpr float ROUNDING_RAD = 1e-5f;

static float limit(float value, float low, float high) { return std::min(std::max(value, low), high); }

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

Joint::Joint(const JointConfig& config, Outside& outside, const Calibration& calibration)
    : config_(config), outside_(outside), calibration_(calibration), min_rad_(config.min_rad),
      max_rad_(config.max_rad), current_ma_(config.max_current_ma), ramp_(config.ramp),
      speed_limit_(config.max_speed_rad_s) {}

double Joint::counts_per_rad() const {
    return config_.direction * config_.gear_ratio * COUNTS_PER_TURN / TWO_PI;
}
float Joint::to_rad(int64_t counts) const { return float((double(counts) - zero_counts_) / counts_per_rad()); }
int64_t Joint::to_counts(float position_rad) const {
    return llround(zero_counts_ + position_rad * counts_per_rad());
}

void Joint::enter(State state, const char* reason) {
    state_ = state;
    reason_ = reason;
    snprintf(text_, sizeof text_, "%s: %s", name_of(state), reason);
    outside_.say(text_);
}

void Joint::fail(const char* reason) {
    if (state_ == State::FAULT) return;  // the first cause is the useful one
    moving_ = blocked_ = mute_ends_ = false;
    setup_step_ = -1;
    off_tries_ = mute_left_ = 0;
    stops_left_ = TRIES;
    enter(State::FAULT, reason);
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

const char* Joint::set_current(int current_ma) {
    if (state_ != State::OFF || setup_step_ >= 0) return "switch off first";
    if (current_ma < 100 || current_ma > config_.max_current_ma) return "outside the allowed current";
    current_ma_ = current_ma;
    return nullptr;
}

const char* Joint::set_ramp(int ramp) {
    if (ramp < 0 || ramp > 255) return "must be 0 to 255";
    ramp_ = ramp;
    return nullptr;
}

const char* Joint::switch_on() {
    if (state_ != State::OFF) return "only possible when off";
    if (off_tries_ > 0 || setup_step_ >= 0) return "still switching";
    if (!driver_answers()) return "the driver doesn't answer";
    setup_step_ = 0;
    tries_ = wait_ = 0;
    reason_ = "switching on";
    return nullptr;
}

const char* Joint::switch_off() {
    moving_ = blocked_ = mute_ends_ = false;
    setup_step_ = -1;
    mute_left_ = 0;
    off_tries_ = TRIES;
    wait_ = 0;
    waiting_for_ = 0;
    if (state_ != State::FAULT) enter(State::OFF, "switched off");
    return nullptr;
}

const char* Joint::clear_fault() {
    if (state_ != State::FAULT) return "there is no fault";
    stops_left_ = 0;
    state_ = State::OFF;  // so that switching off doesn't keep the fault
    return switch_off();
}

const char* Joint::home() {
    if (state_ != State::ON && state_ != State::READY) return "switch on first";
    if (!limits_set_) return "send the limits first";
    if (blocked_) return "blocked. Send resume first";
    if (mute_left_ > 0 || mute_ends_) return "a test is running";
    if (inputs_ < 0) return "the driver hasn't reported its switch";
    enter(State::HOMING, "looking for the switch");
    if (pressed_) seek(Homing::LEAVE, -config_.pressed_side, config_.homing_speed_rad_s);
    else seek(Homing::ENTER, config_.pressed_side, config_.homing_speed_rad_s);
    return nullptr;
}

const char* Joint::resume() {
    if (!blocked_) return "not blocked";
    hold_here();
    blocked_ = false;
    reason_ = "ready";
    return nullptr;
}

const char* Joint::target(float position_rad, float velocity_rad_s) {
    if (state_ != State::READY) return "not ready";
    if (blocked_) return "blocked. Send resume first";
    if (!std::isfinite(position_rad) || !std::isfinite(velocity_rad_s)) return "not a number";
    if (position_rad < min_rad_ - ROUNDING_RAD || position_rad > max_rad_ + ROUNDING_RAD)
        return "outside the position limits";
    if (std::fabs(velocity_rad_s) > config_.max_speed_rad_s + ROUNDING_RAD) return "above the speed limit";
    previous_goal_speed_ = new_for_ > 0 ? goal_speed_ : 0.0f;
    goal_rad_ = limit(position_rad, min_rad_, max_rad_);
    goal_speed_ = velocity_rad_s;
    new_for_ = 2;  // one more than needed, in case the next one is a little late
    return nullptr;
}

const char* Joint::zero_here(int output_counts) {
    if (state_ != State::READY) return "home first";
    if (blocked_) return "blocked. Send resume first";
    if (std::fabs(plan_speed_) > 1e-3f || std::fabs(velocity_rad_s_) > 0.02f) return "still moving";
    if (std::fabs(position_rad()) > LARGEST_ZERO_SHIFT_RAD)
        return "too far from the expected zero. Check edge_rad in config.h";
    const int64_t raw = llround(double(counts_) + raw_offset_);
    calibration_.magnet_at_zero = int32_t(((raw % COUNTS_PER_TURN) + COUNTS_PER_TURN) % COUNTS_PER_TURN);
    calibration_.edge_rad = float(double(edge_counts_ - counts_) / counts_per_rad());
    calibration_.output_at_zero = output_counts < 0 ? 0 : output_counts;
    calibration_.valid = true;
    zero_counts_ = double(counts_);
    hold_here();
    reason_ = "ready";
    outside_.save(calibration_);
    return nullptr;
}

const char* Joint::mute(int duration_ms) {
    if (state_ != State::READY || blocked_) return "not ready";
    if (mute_left_ > 0 || mute_ends_) return "a test is running";
    if (duration_ms < 5 || duration_ms > 2000) return "must be 5 to 2000 ms";
    mute_left_ = int(duration_ms * UPDATE_RATE_HZ / 1000);
    mute_start_ = counts_;
    mute_target_ = last_axis_;
    return nullptr;
}

const char* Joint::pass_on(const mks::Frame& frame) {
    if (state_ != State::OFF || setup_step_ >= 0) return "switch off first";
    const uint8_t code = frame.data[0];
    if (code >= 0xF0 || code == 0x80 || code == 0x91 || code == 0x94 || code == 0x9A)
        return "this message can move the motor";
    outside_.send(frame);
    return nullptr;
}

// ---- Driver ----

void Joint::receive(const mks::Frame& frame) {
    const mks::Reply reply = mks::read_reply(frame, config_.driver_id);
    if (!reply.valid) {
        bad_frames_++;
        return;
    }
    if (reply.code == waiting_for_) acknowledged_ = int(reply.value);
    switch (reply.code) {
        case mks::READ_POSITION:
            counts_ = reply.value;
            if (!heard_) previous_counts_ = counts_;
            heard_ = fresh_ = true;
            break;
        case mks::READ_RAW_POSITION:
            raw_counts_ = reply.value;
            raw_fresh_ = true;
            break;
        case mks::READ_INPUTS: {
            const bool now = ((reply.value >> config_.switch_bit) & 1) == config_.switch_pressed_level;
            if (inputs_ < 0) pressed_ = switch_level_ = now;
            if (now != switch_level_) {
                switch_level_ = now;
                same_inputs_ = 0;
                first_change_ = counts_;
            }
            if (++same_inputs_ >= STEADY_READINGS) pressed_ = now;
            inputs_ = int(reply.value);
            break;
        }
        case mks::READ_PROTECTION:
            if (reply.value == 1 && state_ != State::OFF)
                fail("the driver's own protection released the motor");
            break;
        case mks::MOVE_TO:
            if (reply.value == 0) refused_moves_++;
            break;
    }
}

void Joint::read_position() {
    if (!fresh_) {
        if (missed_ < 1000) missed_++;
        if (missed_ >= config_.missed_replies && state_ != State::OFF) fail("the driver doesn't answer");
        return;
    }
    const int64_t moved = counts_ - previous_counts_;
    const int updates = missed_ + 1;
    // Faster than the driver's top speed means that it restarted, and its counts with it
    const double possible = double(mks::MAX_SPEED_RPM) / 60 * UPDATE_S * COUNTS_PER_TURN * (updates + 1);
    if (std::fabs(double(moved)) > possible && state_ != State::OFF) fail("the driver's position jumped");
    const float speed = float(double(moved) / counts_per_rad() / (updates * UPDATE_S));
    velocity_rad_s_ += 0.2f * (speed - velocity_rad_s_);
    previous_counts_ = counts_;
    missed_ = 0;
    fresh_ = false;
}

void Joint::ask_driver() {
    outside_.send(mks::ask(config_.driver_id, mks::READ_POSITION));
    const bool homing = state_ == State::HOMING;
    if (homing || tick_ % 20 == 0) outside_.send(mks::ask(config_.driver_id, mks::READ_INPUTS));
    if (homing && homing_ == Homing::READ_MAGNET) {
        outside_.send(mks::ask(config_.driver_id, mks::READ_RAW_POSITION));
    }
    if (tick_ % 40 == 10) outside_.send(mks::ask(config_.driver_id, mks::READ_PROTECTION));
}

void Joint::update() {
    tick_++;
    if (mute_left_ > 0) {
        if (--mute_left_ > 0) return;
        mute_ends_ = true;
        fresh_ = false;
        missed_ = 0;
        ask_driver();
        return;
    }
    if (mute_ends_ && fresh_) end_mute();
    read_position();

    if (off_tries_ > 0) step_switch_off();
    if (setup_step_ >= 0) step_setup();
    if (state_ == State::HOMING) step_homing();
    if (moving_ && !mute_ends_) {
        plan();
        check_blocked();
        if (moving_) send_move();
    }
    if (state_ == State::FAULT && stops_left_ > 0 && tick_ % 4 == 0) {
        outside_.send(mks::stop(config_.driver_id, uint8_t(ramp_)));
        if (missed_ == 0) stops_left_--;
    }
    ask_driver();
}

void Joint::step_switch_off() {
    if (waiting_for_ == mks::ENABLE && acknowledged_ == 1) {
        off_tries_ = 0;
        waiting_for_ = 0;
        return;
    }
    if (wait_-- > 0) return;
    if (waiting_for_ == mks::ENABLE && --off_tries_ == 0) {
        waiting_for_ = 0;
        fail("the driver didn't confirm switching off. Press the emergency stop");
        return;
    }
    waiting_for_ = mks::ENABLE;
    acknowledged_ = -1;
    wait_ = ANSWER_TIME;
    outside_.send(mks::enable(config_.driver_id, false));
}

void Joint::step_setup() {
    const uint16_t id = config_.driver_id;
    const mks::Frame frames[] = {
        mks::set_replies(id), mks::set_work_mode(id), mks::set_microsteps(id),
        mks::set_current(id, uint16_t(current_ma_)), mks::set_protection_off(id), mks::enable(id, true)};
    const int count = int(sizeof frames / sizeof frames[0]);

    if (setup_step_ == count) {  // on. Wait for a reading from after that
        if (wait_-- > 0) return;
        if (missed_ > 0) {
            fail("the driver doesn't answer");
            return;
        }
        setup_step_ = -1;
        zero_counts_ = double(counts_);
        hold_here();
        moving_ = true;
        enter(State::ON, "holding, position unknown");
        return;
    }
    const mks::Frame& frame = frames[setup_step_];
    if (tries_ > 0 && acknowledged_ == 1) {
        setup_step_++;
        tries_ = 0;
        waiting_for_ = 0;
        wait_ = setup_step_ == count ? 2 : 0;
        return;
    }
    if (wait_-- > 0) return;
    if (tries_ == TRIES) {
        snprintf(text_, sizeof text_, "the driver refused or ignored message %02X", frame.data[0]);
        outside_.say(text_);
        fail("the driver didn't accept its settings");
        return;
    }
    tries_++;
    waiting_for_ = frame.data[0];
    acknowledged_ = -1;
    wait_ = ANSWER_TIME;
    outside_.send(frame);
}

// ---- Homing ----

// The switch is pressed over half of the range. The edge is always found while leaving the pressed half, so
// that the switch's own play and the slack in the gears act the same way each time.
void Joint::seek(Homing phase, int direction, float speed_rad_s) {
    homing_ = phase;
    phase_start_rad_ = position_rad();
    speed_limit_ = speed_rad_s;
    goal_rad_ = plan_rad_ + direction * 2 * (config_.max_rad - config_.min_rad);  // the switch ends it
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
            if (pressed_ && std::fabs(position_rad() - to_rad(first_change_)) > config_.edge_margin_rad)
                seek(Homing::FIND_EDGE, -config_.pressed_side, config_.edge_speed_rad_s);
            else if (moved > range) fail("the switch never closed");
            break;
        case Homing::FIND_EDGE:
            if (!pressed_) {
                edge_counts_ = first_change_;
                goal_rad_ = plan_rad_;
                homing_ = Homing::STOP;
                wait_ = SETTLE_TIME;
            } else if (moved > 4 * config_.edge_margin_rad) {
                fail("the switch didn't open again where it closed");
            }
            break;
        case Homing::STOP:
            if (wait_-- > 0) break;
            raw_fresh_ = false;
            wait_ = ANSWER_TIME;
            homing_ = Homing::READ_MAGNET;
            break;
        case Homing::READ_MAGNET:
            if (raw_fresh_) finish_homing();
            else if (wait_-- == 0) fail("no magnet angle. The driver needs firmware V1.0.6 or newer");
            break;
    }
}

void Joint::finish_homing() {
    const double plan_counts = zero_counts_ + plan_rad_ * counts_per_rad();
    const float edge_rad = calibration_.valid ? calibration_.edge_rad : config_.edge_rad;
    raw_offset_ = double(raw_counts_ - counts_);
    double zero = double(edge_counts_) - edge_rad * counts_per_rad();  // from the switch alone
    edge_error_rad_ = 0;
    if (calibration_.valid) {  // the switch tells the motor turn, the magnet the angle within it
        const double turns = (zero + raw_offset_ - calibration_.magnet_at_zero) / COUNTS_PER_TURN;
        const double error_turns = turns - std::round(turns);
        edge_error_rad_ = float(error_turns * COUNTS_PER_TURN / counts_per_rad());
        zero = calibration_.magnet_at_zero + std::round(turns) * COUNTS_PER_TURN - raw_offset_;
        if (std::fabs(error_turns) > LARGEST_EDGE_ERROR_TURNS) {
            fail("the switch and the magnet disagree. Check both, then calibrate again");
            return;
        }
    }
    zero_counts_ = zero;
    plan_rad_ = goal_rad_ = float((plan_counts - zero) / counts_per_rad());
    plan_speed_ = 0;
    speed_limit_ = config_.max_speed_rad_s;
    enter(State::READY, calibration_.valid ? "ready" : "ready, but not calibrated");
}

// ---- Motion ----

void Joint::hold_here() {
    plan_rad_ = goal_rad_ = position_rad();
    plan_speed_ = goal_speed_ = previous_goal_speed_ = 0;
    new_for_ = 0;
    behind_s_ = 0;
}

// The same rules as the simulated arm, `PhysicsArm._plan`: on its own it ramps up and stops at the target.
// While new targets keep coming, their speeds set the pace instead.
void Joint::plan() {
    const float before = plan_rad_;
    const float distance = goal_rad_ - plan_rad_;
    const float way = distance < 0 ? -1.0f : 1.0f, left = std::fabs(distance);
    float passing = 0, paced = 0;
    if (new_for_ > 0) {
        passing = std::max(0.0f, way * goal_speed_);
        paced = std::max(passing, way * previous_goal_speed_);
        new_for_--;
    }
    const float ramp = acceleration() * UPDATE_S;
    const float speed = std::min({
        speed_limit_,
        left / UPDATE_S,  // never past the target
        std::max(paced, std::sqrt(passing * passing + 2 * acceleration() * left)),
        std::max(paced, way * plan_speed_) + ramp});
    plan_rad_ += way * speed * UPDATE_S;
    // Wait for a joint that can't keep up. Otherwise it would later rush to catch up.
    const float here = position_rad();
    plan_rad_ = limit(plan_rad_, here - config_.largest_lead_rad, here + config_.largest_lead_rad);
    plan_speed_ = limit((plan_rad_ - before) / UPDATE_S, -speed_limit_, speed_limit_);
}

void Joint::check_blocked() {
    const bool behind = std::fabs(plan_rad_ - position_rad()) > config_.blocked_rad;
    behind_s_ = behind ? behind_s_ + UPDATE_S : 0.0f;
    if (behind_s_ < config_.blocked_s) return;
    if (state_ == State::HOMING) {
        fail("blocked while homing");
        return;
    }
    hold_here();  // so that it stops pushing
    if (state_ == State::READY) {
        blocked_ = true;
        reason_ = "blocked";
    }
    outside_.say("blocked: something holds the joint. It stays where it is");
}

void Joint::send_move() {
    // The driver's target runs ahead of the plan, so that it never gets there and stops between two messages
    float ahead = plan_rad_ + plan_speed_ * config_.look_ahead_s;
    const bool passes = new_for_ > 0 && goal_speed_ * plan_speed_ > 0;
    if (!passes) {
        const float braking = plan_speed_ * std::fabs(plan_speed_) / (2 * acceleration());
        if (std::fabs(braking) < std::fabs(ahead - plan_rad_)) ahead = plan_rad_ + braking;
        if (plan_speed_ > 0 && goal_rad_ >= plan_rad_) ahead = std::min(ahead, goal_rad_);
        if (plan_speed_ < 0 && goal_rad_ <= plan_rad_) ahead = std::max(ahead, goal_rad_);
    }
    if (state_ == State::READY)  // homing can end outside narrow limits, so the way back in is allowed
        ahead = limit(ahead, std::min(min_rad_, plan_rad_), std::max(max_rad_, plan_rad_));

    const int64_t axis = to_counts(ahead);
    if (std::llabs(axis) > mks::MAX_AXIS) {
        fail("too many motor turns. Restart the driver");
        return;
    }
    // The speed that brings it there in the look-ahead time. It evens out the rounding to whole rpm
    const float here = position_rad() + plan_speed_ * UPDATE_S;  // the reading is one update old
    const float rpm_per_rad_s = config_.gear_ratio * 60 / float(TWO_PI);
    const float speed = std::fabs(ahead - here) / config_.look_ahead_s;
    const float most = std::min(1.1f * config_.max_speed_rad_s * rpm_per_rad_s, float(mks::MAX_SPEED_RPM));
    const float rpm = limit(std::round(speed * rpm_per_rad_s), 1.0f, most);  // 0 would mean stop
    last_axis_ = axis;
    outside_.send(mks::move_to(config_.driver_id, int32_t(axis), uint16_t(rpm), uint8_t(ramp_)));
}

void Joint::end_mute() {
    mute_ends_ = false;
    snprintf(text_, sizeof text_, "after silence: moved %.4f rad, ended %.4f rad from the last target",
             double(counts_ - mute_start_) / counts_per_rad(), double(counts_ - mute_target_) / counts_per_rad());
    outside_.say(text_);
    previous_counts_ = counts_;
    velocity_rad_s_ = 0;
    hold_here();
}
