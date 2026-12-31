// Tests of the joint logic against a simulated joint. Run them with run_tests.py.
#include <cstdio>
#include <functional>
#include <memory>
#include <string>

#include "console.h"
#include "fake_joint.h"

static int failures = 0;
static const char* current_test = "";
#define CHECK(condition)                                                                      \
    do {                                                                                      \
        if (!(condition)) {                                                                   \
            failures++;                                                                       \
            printf("FAILED %s, line %d: %s\n", current_test, __LINE__, #condition);           \
        }                                                                                     \
    } while (0)

static constexpr double LARGEST_CHANGE = 1.76 / 0.125 * UPDATE_S + 0.025;  // rad/s, plus the rounding to whole steps

struct Bench : Board {  // the firmware's logic and a simulated joint
    FakeJoint real;
    JointConfig config;
    Calibration saved;
    std::string said;
    std::unique_ptr<Joint> joint;
    std::unique_ptr<Console> console;
    bool stepped = false;
    double lowest = 100, highest = -100;

    explicit Bench(JointConfig settings = {}, Calibration calibration = {}) : config(settings) {
        real.built = settings;
        start(calibration);
    }
    void start(Calibration calibration) {  // the control board starts
        joint = std::make_unique<Joint>(config, *this, calibration);
        console = std::make_unique<Console>(*joint, *this, config);
    }
    void enable_driver(bool on) override { real.enable(on); }
    void free_windings(bool on) override { real.short_windings(!on); }
    void step(const Steps& steps) override {
        real.step(steps);
        stepped = true;
    }
    void save(const Calibration& calibration) override { saved = calibration; }
    void say(const char* text) override { said += std::string(text) + "\n"; }
    void hang() override {}

    void run(double seconds, const std::function<void(double)>& each = nullptr) {
        for (int i = 0; i < std::lround(seconds * UPDATE_RATE_HZ); i++) {
            if (each) each(i * double(UPDATE_S));
            stepped = false;
            joint->update(real.read());
            if (!stepped) real.step(Steps{});
            lowest = std::min(lowest, real.true_rad);
            highest = std::max(highest, real.true_rad);
        }
    }
    void type(const char* line) {
        while (*line) console->take(*line++);
        console->take('\n');
    }
    bool heard(const char* text) const { return said.find(text) != std::string::npos; }
    State state() const { return joint->state(); }
    void switch_on() {
        run(0.1);
        CHECK(!joint->switch_on());
        run(0.3);
        CHECK(state() == State::ON);
    }
    void start_homing() {
        switch_on();
        CHECK(!joint->set_limits(config.min_rad, config.max_rad));
        CHECK(!joint->home());
    }
    void make_ready() {
        start_homing();
        run(40);
        CHECK(state() == State::READY);
        real.fastest = real.fastest_change = 0;
    }
    void go(float goal_rad) {
        CHECK(!joint->target(goal_rad, 0));
        run(5);
        CHECK(std::fabs(joint->position_rad() - goal_rad) < 1e-4);
    }
};

static void pulses_add_up_and_are_even() {
    double at = 0.3;
    long total = 0;
    int direction = 1;
    double last_us = 0, shortest = 1e9, longest = 0;
    for (int update = 0; update < 400; update++) {  // 2.37 steps an update
        Steps steps;
        CHECK(make_steps(at, at + 2.37, direction, steps));
        at += 2.37;
        total += steps.count * steps.direction;
        for (int i = 0; i < steps.count; i++) {
            const double now_us = update * double(UPDATE_US) + steps.start_us[i];
            if (last_us > 0) {
                shortest = std::min(shortest, now_us - last_us);
                longest = std::max(longest, now_us - last_us);
            }
            last_us = now_us;
        }
    }
    CHECK(total == std::lround(std::floor(at + 0.5)));
    CHECK(longest - shortest < 30);  // of about 2110 us
    Steps back;
    CHECK(make_steps(10, 5, 1, back) && back.direction == -1 && back.count == 5);
    CHECK(back.start_us[0] >= TURN_AROUND_US);
    CHECK(!make_steps(0, 500, 1, back) && back.count == 0);
}

static void switching_on_holds_still() {
    Bench bench;
    bench.run(0.1);
    CHECK(!bench.real.motor_on && bench.real.shorted);
    bench.switch_on();
    CHECK(bench.real.motor_on && !bench.real.shorted && !bench.real.enabled_while_shorted);
    const double before = bench.real.true_rad;
    bench.run(2);
    CHECK(bench.real.true_rad == before);
    CHECK(!bench.joint->position_known());
    CHECK(bench.joint->target(0, 0) != nullptr);
    CHECK(bench.joint->home() != nullptr);  // no limits yet
}

static void homing_finds_the_angle_from_anywhere() {
    for (int direction : {1, -1}) for (int side : {1, -1}) for (int sensor : {1, -1}) for (double edge : {0.0, 0.3}) {
        JointConfig config;
        config.direction = direction;
        config.pressed_side = side;
        config.output_direction = sensor;
        config.edge_rad = float(edge);
        for (double start : {-1.9, -0.2, -0.001, 0.0, 0.02, 0.31, 1.9}) {
            Bench bench(config);
            bench.real.true_rad = start;
            bench.make_ready();
            CHECK(std::fabs(bench.joint->position_rad() - bench.real.true_rad) < 0.0005);
            CHECK(!bench.real.bad_pulses);
            CHECK(!bench.joint->calibration().valid);
        }
    }
}

static void calibration_corrects_the_edge() {
    Bench first;
    first.real.built.edge_rad = 0.05f;  // the switch isn't quite where the firmware thinks
    first.make_ready();
    // Turn the joint to its real zero, as a person would with the alignment mark
    first.go(float(first.joint->position_rad() - first.real.true_rad));
    CHECK(std::fabs(first.real.true_rad) < 0.0005);
    CHECK(!first.joint->zero_here());
    CHECK(first.saved.valid && std::fabs(first.saved.edge_rad - 0.05) < 0.0005);
    CHECK(std::fabs(first.joint->output_rad()) < 0.001);

    Bench again({}, first.saved);
    again.real.built.edge_rad = 0.05f;
    again.make_ready();
    CHECK(std::fabs(again.joint->position_rad() - again.real.true_rad) < 0.0005);
    CHECK(std::isnan(again.joint->edge_shift_rad()));  // nothing to compare the first homing with
    again.real.built.edge_rad = 0.052f;                // the switch moves a little
    CHECK(!again.joint->home());
    again.run(30);
    CHECK(std::fabs(again.joint->edge_shift_rad() - 0.002) < 0.0005);
}

static void homing_gives_up_safely() {
    for (bool sensor : {true, false}) {  // a broken switch: the joint runs into its hard stop
        Bench bench;
        bench.real.sensor = sensor;
        bench.real.built.edge_rad = 9;
        bench.real.wall_above = 2.0;
        bench.start_homing();
        bench.run(40);
        CHECK(bench.state() == (sensor ? State::ON : State::FAULT));
        CHECK(bench.joint->lost_steps() == sensor);
        CHECK(bench.real.motor_on);  // it still holds
        CHECK(!bench.joint->position_known());
    }
    Bench wrong;  // the motor turns the other way than config.h says
    wrong.real.built.direction = -1;
    wrong.start_homing();
    const double before = wrong.real.true_rad;
    wrong.run(5);
    CHECK(wrong.state() == State::ON && std::fabs(wrong.real.true_rad - before) < 0.1);
}

static void moves_reach_the_target_and_stop() {
    Bench bench;
    bench.make_ready();
    for (float goal : {1.9f, -1.9f, 0.0f, 0.001f, 0.5f}) {
        const double start = bench.real.true_rad;
        bench.lowest = bench.highest = start;
        bench.go(goal);
        CHECK(std::fabs(bench.real.true_rad - goal) < 0.0005);
        CHECK(bench.highest < std::max(start, double(goal)) + 0.0005);  // never past it
        CHECK(bench.lowest > std::min(start, double(goal)) - 0.0005);
    }
    CHECK(bench.real.fastest < 1.78 && bench.real.fastest > 1.74);
    CHECK(bench.real.fastest_change < LARGEST_CHANGE);
    CHECK(!bench.joint->set_speed(0.3f));
    bench.real.fastest = 0;
    bench.joint->target(-1.0f, 0);
    bench.run(8);
    CHECK(bench.real.fastest < 0.32 && std::fabs(bench.real.true_rad + 1) < 0.0005);
    CHECK(bench.joint->set_speed(5) != nullptr && bench.joint->set_speed(NAN) != nullptr);
}

static void a_stream_of_targets_is_followed_closely() {
    Bench bench;
    bench.make_ready();
    bench.go(0);
    double worst = 0, before = 0;
    bench.run(9, [&](double t) {
        if (t > 0) worst = std::max(worst, std::fabs(bench.real.true_rad - before));
        const double fade = std::min(t / 3, 1.0);
        const double goal = 0.8 * fade * fade * (3 - 2 * fade) * std::sin(2.0 * t);  // up to 1.6 rad/s
        CHECK(!bench.joint->target(float(goal), float((goal - before) / UPDATE_S)));
        before = goal;
    });
    printf("  largest distance to a moving target: %.4f rad\n", worst);
    CHECK(worst < 0.002);
    CHECK(bench.real.fastest_change < LARGEST_CHANGE);
    CHECK(bench.state() == State::READY);
}

static void the_steps_never_jump() {
    // Whatever the computer sends, the motor must be able to follow, or it slips unnoticed
    Bench bench;
    bench.make_ready();
    bench.go(0);
    unsigned dice = 1;
    bench.run(60, [&](double) {
        dice = dice * 1103515245 + 12345;
        const float a = float((dice >> 16) % 1000) / 500 - 1;
        dice = dice * 1103515245 + 12345;
        const float b = float((dice >> 16) % 1000) / 500 - 1;
        if ((dice >> 8) % 3 == 0) CHECK(!bench.joint->target(1.92f * a, 1.76f * b));
    });
    CHECK(bench.real.fastest_change < LARGEST_CHANGE);
    CHECK(bench.real.fastest < 1.78);
    CHECK(bench.lowest > -1.921 && bench.highest < 1.921);
    CHECK(!bench.real.bad_pulses);
}

static void bad_targets_are_refused_whole() {
    Bench bench;
    bench.make_ready();
    bench.go(0.5f);
    for (float position : {1.93f, -1.93f, NAN, INFINITY}) CHECK(bench.joint->target(position, 0) != nullptr);
    CHECK(bench.joint->target(0, 1.8f) != nullptr);
    CHECK(bench.joint->target(0, NAN) != nullptr);
    bench.run(1);
    CHECK(std::fabs(bench.real.true_rad - 0.5) < 0.0005);
    CHECK(bench.joint->set_limits(-1, 1) != nullptr);  // not while ready

    Bench narrow;
    narrow.run(0.1);
    CHECK(narrow.joint->set_limits(-2, 1) != nullptr);
    CHECK(narrow.joint->set_limits(1, -1) != nullptr);
    CHECK(narrow.joint->set_limits(NAN, 1) != nullptr);
    narrow.switch_on();
    CHECK(!narrow.joint->set_limits(0.35f, 1.745f));  // the switch's edge is outside
    narrow.joint->home();
    narrow.run(30);
    CHECK(narrow.state() == State::READY);
    CHECK(narrow.joint->target(0.34f, 0) != nullptr);
    narrow.go(0.35f);
}

static void silence_from_the_computer_ends_at_the_last_target() {
    for (float goal_end : {0.7f, 1.92f}) {  // in the open, and at a position limit
        Bench bench;
        bench.make_ready();
        bench.go(-1);
        float goal = -1;
        bench.run((goal_end + 1) / 1.7, [&](double) {
            goal = std::min(goal + 1.7f * UPDATE_S, goal_end);
            bench.joint->target(goal, 1.7f);
        });
        bench.highest = -100;
        bench.run(2);  // nothing more arrives
        printf("  passed the last target by %.4f rad after silence\n", bench.highest - goal);
        CHECK(bench.highest < goal + 0.12 && bench.highest < 1.921);
        CHECK(std::fabs(bench.real.true_rad - goal) < 0.0005);
        CHECK(bench.real.fastest_change < LARGEST_CHANGE);
        CHECK(bench.state() == State::READY);
    }
}

static void lost_steps_stop_the_joint() {
    Bench bench;
    bench.real.slack_rad = 0.014;  // 0.8 degrees, twice what is expected
    bench.make_ready();
    bench.go(-1);
    CHECK(!bench.joint->lost_steps());
    bench.real.wall_above = 0.2;
    bench.joint->target(1, 0);
    bench.run(2);
    CHECK(bench.joint->lost_steps() && bench.state() == State::ON);
    CHECK(bench.real.motor_on);
    CHECK(bench.joint->target(0, 0) != nullptr);
    CHECK(!bench.joint->position_known());
    const long steps = bench.real.steps;
    bench.real.wall_above = 10;
    bench.run(2);
    CHECK(bench.real.steps == steps);  // stays when the way is free again
    CHECK(!bench.joint->home());
    bench.run(30);
    CHECK(bench.state() == State::READY && !bench.joint->lost_steps());
    bench.go(1);
    CHECK(std::fabs(bench.real.true_rad - 1) < 0.0005);
}

static void without_the_sensor_lost_steps_go_unnoticed() {
    // This is how the arm's joints will be. Only the next homing shows it
    for (bool fitted : {false, true}) {
        Bench bench;
        bench.real.sensor = fitted;
        bench.make_ready();
        CHECK(!bench.joint->set_watch(false));
        bench.go(-1);
        bench.real.wall_above = 0.2;
        bench.joint->target(1, 0);
        bench.run(3);
        CHECK(bench.state() == State::READY && !bench.joint->lost_steps());
        CHECK(std::fabs(bench.joint->position_rad() - bench.real.true_rad) > 0.7);  // wrong, and it doesn't know
        bench.real.wall_above = 10;
        CHECK(!bench.joint->home());
        bench.run(40);
        CHECK(std::fabs(bench.joint->position_rad() - bench.real.true_rad) < 0.0005);
        CHECK(std::fabs(bench.joint->edge_shift_rad()) > 0.7);
    }
}

static void a_silent_sensor_is_a_fault() {
    Bench bench;
    bench.make_ready();
    bench.joint->target(-1, 0);
    bench.run(0.5);
    bench.real.sensor = false;
    bench.run(0.05);
    CHECK(bench.state() == State::READY);
    bench.run(0.3);
    CHECK(bench.state() == State::FAULT && bench.real.motor_on);
    const long steps = bench.real.steps;
    bench.run(1);
    CHECK(bench.real.steps == steps);
    CHECK(bench.real.fastest_change < LARGEST_CHANGE);
}

static void lost_power_releases_the_motor_for_good() {
    Bench bench;
    bench.make_ready();
    bench.go(1);
    bench.joint->target(-1, 0);
    bench.run(0.3);
    bench.real.supply_v = 0;
    bench.real.fall_rad_s = -0.1;
    bench.run(0.03);
    CHECK(bench.state() == State::FAULT && !bench.real.motor_on && bench.real.shorted);
    bench.run(2);
    bench.real.supply_v = 24;  // the emergency stop is released
    const long steps = bench.real.steps;
    bench.run(1);
    CHECK(!bench.real.motor_on && bench.real.steps == steps);
    CHECK(bench.joint->switch_on() != nullptr);
    CHECK(!bench.joint->clear_fault());
    bench.real.fall_rad_s = 0;
    bench.make_ready();
    CHECK(std::fabs(bench.joint->position_rad() - bench.real.true_rad) < 0.0005);

    Bench off;
    off.real.supply_v = 0;
    off.run(1);
    CHECK(off.state() == State::OFF);  // no fault as long as the motor is off
    CHECK(off.joint->switch_on() != nullptr);

    Bench dip;
    dip.make_ready();
    dip.real.supply_v = 10;
    dip.run(0.01);
    dip.real.supply_v = 24;
    dip.run(0.1);
    CHECK(dip.state() == State::READY);
}

static void a_restarted_board_lets_the_joint_sink() {
    Bench bench;
    bench.make_ready();
    bench.go(1);
    bench.start(bench.saved);
    CHECK(bench.state() == State::OFF && !bench.real.motor_on && bench.real.shorted);
    bench.make_ready();
}

static void switching_off() {
    Bench bench;
    bench.make_ready();
    bench.joint->target(1, 0);
    bench.run(0.3);
    CHECK(!bench.joint->switch_off());
    CHECK(bench.state() == State::OFF && !bench.real.motor_on && bench.real.shorted);
    CHECK(!bench.real.enabled_while_shorted);
    bench.stepped = false;
    bench.run(1);
    CHECK(!bench.stepped);
    bench.joint->switch_on();
    bench.run(0.1);
    bench.joint->switch_off();  // while still switching on
    bench.run(1);
    CHECK(bench.state() == State::OFF && !bench.real.motor_on && !bench.real.enabled_while_shorted);
    bench.make_ready();
}

static void text_commands() {
    Bench bench;
    bench.run(0.1);
    for (const char* line : {"nonsense", "limits 1", "limits a b", "target", "target 1 2 3", "on 5", "speed nan", "speed 9",
                             "watch 2", "stream 500", "resume", "home"}) {
        bench.said.clear();
        bench.type(line);
        CHECK(bench.heard("error "));
    }
    bench.said.clear();
    bench.type("target 0 0");
    CHECK(bench.heard("error target: not ready"));
    bench.type(std::string(500, 'x').c_str());
    CHECK(bench.heard("too long"));
    bench.said.clear();
    for (const char* line : {"limits -1.9 1.9", "speed 1", "watch 1", "stream 50", "info", "state", "on"}) bench.type(line);
    CHECK(!bench.heard("error ") && bench.heard("speed_limit_rad_s=1.000") && bench.heard("state=off"));
    CHECK(bench.heard("supply_v=24.00"));
    bench.run(0.3);
    bench.type("home");
    bench.run(30);
    bench.type("target 0.25");
    bench.run(3);
    bench.said.clear();
    bench.type("state");
    CHECK(bench.heard("state=ready known=1 position_rad=0.250"));
    bench.type("target 0");
    bench.run(3);
    bench.said.clear();
    bench.type("zero");
    bench.type("state");
    CHECK(bench.heard("ok zero") && (bench.heard("output_rad=0.0000") || bench.heard("output_rad=-0.0000")));
}

int main() {
    const struct { const char* name; void (*run)(); } tests[] = {
#define TEST(name) {#name, name}
        TEST(pulses_add_up_and_are_even), TEST(switching_on_holds_still), TEST(homing_finds_the_angle_from_anywhere),
        TEST(calibration_corrects_the_edge), TEST(homing_gives_up_safely), TEST(moves_reach_the_target_and_stop),
        TEST(a_stream_of_targets_is_followed_closely), TEST(the_steps_never_jump), TEST(bad_targets_are_refused_whole),
        TEST(silence_from_the_computer_ends_at_the_last_target), TEST(lost_steps_stop_the_joint),
        TEST(without_the_sensor_lost_steps_go_unnoticed), TEST(a_silent_sensor_is_a_fault),
        TEST(lost_power_releases_the_motor_for_good), TEST(a_restarted_board_lets_the_joint_sink), TEST(switching_off),
        TEST(text_commands),
    };
    const int count = int(sizeof tests / sizeof tests[0]);
    int passed = 0;
    for (const auto& test : tests) {
        current_test = test.name;
        const int before = failures;
        test.run();
        passed += failures == before;
        printf("%s %s\n", failures == before ? "passed" : "FAILED", test.name);
    }
    printf("%d of %d tests passed\n", passed, count);
    return failures > 0;
}
