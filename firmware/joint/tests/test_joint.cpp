// Tests of the joint logic against a simulated driver. Run them with run_tests.py.
#include <cstdio>
#include <cstring>
#include <functional>
#include <string>

#include "console.h"
#include "fake_driver.h"

static int failures = 0;
static const char* current_test = "";
#define CHECK(condition)                                                                      \
    do {                                                                                      \
        if (!(condition)) {                                                                   \
            failures++;                                                                       \
            printf("FAILED %s, line %d: %s\n", current_test, __LINE__, #condition);           \
        }                                                                                     \
    } while (0)

struct Bench : Board {  // the joint, its driver and the wires between them
    FakeDriver driver;
    JointConfig config;
    Calibration saved;
    std::string said;
    Joint joint;
    Console console;
    int sent = 0;
    int drop_every = 0;       // lose each n-th message
    bool corrupt = false;
    double fastest = 0;       // rad/s, of the real joint
    double lowest = 100, highest = -100;

    explicit Bench(JointConfig settings = {}, Calibration calibration = {})
        : config(settings), joint(settings, *this, calibration), console(joint, *this, settings) {
        driver.joint = settings;
        driver.restart();
    }
    void send(const mks::Frame& frame) override {
        sent++;
        if (drop_every && sent % drop_every == 0) return;
        for (mks::Frame reply : driver.take(frame)) {
            if (corrupt) reply.data[1] ^= 0x10;
            console.show(reply);
            joint.receive(reply);
        }
    }
    void save(const Calibration& calibration) override { saved = calibration; }
    void say(const char* text) override { said += std::string(text) + "\n"; }
    bool set_bus_rate(uint32_t) override { return true; }
    int output_counts() override { return int(std::lround((driver.true_rad + 4) * 4096 / 6.283185307)) % 4096; }
    void hang() override {}

    void run(double seconds, const std::function<void(double)>& each = nullptr) {
        for (int i = 0; i < std::lround(seconds * UPDATE_RATE_HZ); i++) {
            if (each) each(i * double(UPDATE_S));
            joint.update();
            for (int k = 0; k < 5; k++) {
                const double before = driver.true_rad;
                driver.step(0.001);
                fastest = std::max(fastest, std::fabs(driver.true_rad - before) / 0.001);
                lowest = std::min(lowest, driver.true_rad);
                highest = std::max(highest, driver.true_rad);
            }
        }
    }
    void type(const char* line) {
        while (*line) console.take(*line++);
        console.take('\n');
    }
    bool heard(const char* text) const { return said.find(text) != std::string::npos; }
    void switch_on() {
        run(0.2);
        CHECK(!joint.switch_on());
        run(0.3);
        CHECK(joint.state() == State::ON);
    }
    void make_ready() {
        switch_on();
        CHECK(!joint.set_limits(config.min_rad, config.max_rad));
        CHECK(!joint.home());
        run(40);
        CHECK(joint.state() == State::READY);
        fastest = 0;
    }
};

static void messages_match_the_manual() {
    // Examples printed in the maker's CAN manual V1.0.5
    const auto same = [](const mks::Frame& frame, std::initializer_list<uint8_t> bytes) {
        return frame.length == bytes.size() && !memcmp(frame.data, bytes.begin(), bytes.size());
    };
    CHECK(same(mks::move_to(1, 0x4000, 600, 2), {0xF5, 0x02, 0x58, 0x02, 0x00, 0x40, 0x00, 0x92}));
    CHECK(same(mks::stop(1, 4), {0xF5, 0, 0, 4, 0, 0, 0, 0xFA}));
    CHECK(same(mks::set_work_mode(1), {0x82, 5, 0x88}));
    CHECK(same(mks::set_current(1, 800), {0x83, 0x03, 0x20, 0xA7}));
    CHECK(same(mks::move_to(1, -1, 1, 0), {0xF5, 0, 1, 0, 0xFF, 0xFF, 0xFF, 0xF4}));
    mks::Frame reply;
    reply.id = 1;
    reply.length = 8;
    const uint8_t minus_two[] = {0x31, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFE};
    CHECK(mks::read_reply(mks::message(1, minus_two, 7), 1).value == -2);
    CHECK(!mks::read_reply(mks::message(2, minus_two, 7), 1).valid);
}

static void switching_on_sets_up_the_driver() {
    Bench bench;
    CHECK(bench.joint.switch_on() != nullptr);  // nothing heard from the driver yet
    bench.switch_on();
    CHECK(!bench.driver.protection);
    CHECK(bench.driver.enabled);
    const double before = bench.driver.true_rad;
    bench.run(2);
    CHECK(std::fabs(bench.driver.true_rad - before) < 1e-4);
    CHECK(!bench.joint.position_known());
    CHECK(bench.joint.target(0, 0) != nullptr);
    CHECK(bench.joint.home() != nullptr);  // no limits yet
}

static void a_refused_setting_is_a_fault() {
    for (uint8_t code : {0x82, 0x83, 0x84, 0x88, 0x8C, 0xF3}) {
        Bench bench;
        bench.driver.refuses = code;
        bench.run(0.2);
        bench.joint.switch_on();
        bench.run(3);
        CHECK(bench.joint.state() == State::FAULT);
        CHECK(!bench.driver.enabled);
    }
}

static void homing_finds_the_angle_from_anywhere() {
    for (int direction : {1, -1}) for (int side : {1, -1}) for (double edge : {0.0, 0.3}) {
        JointConfig config;
        config.direction = direction;
        config.pressed_side = side;
        config.edge_rad = float(edge);
        for (double start : {-1.9, -0.2, -0.001, 0.0, 0.02, 0.31, 1.9}) {
            Bench bench(config);
            bench.driver.true_rad = start;
            bench.driver.restart();
            bench.make_ready();
            CHECK(std::fabs(bench.joint.position_rad() - bench.driver.true_rad) < 0.002);
            CHECK(!bench.joint.calibration().valid);
        }
    }
}

static void calibration_makes_homing_exact() {
    Bench first;
    first.driver.joint.edge_rad = 0.05f;  // the switch isn't quite where the firmware thinks
    first.make_ready();
    // Turn the joint to its real zero, as a person would with the alignment mark
    first.joint.target(float(first.joint.position_rad() - first.driver.true_rad), 0);
    first.run(3);
    const double mark = first.driver.true_rad;
    CHECK(std::fabs(mark) < 0.001);
    CHECK(!first.joint.zero_here(first.output_counts()));
    CHECK(first.saved.valid);
    CHECK(std::fabs(first.saved.edge_rad - 0.05) < 0.002);

    for (double moved_edge : {-0.03, 0.0, 0.03}) {  // the switch may be off by up to 0.04 rad
        for (double start : {-1.5, 0.2, 1.2}) {
            Bench again({}, first.saved);
            again.driver.joint.edge_rad = float(0.05 + moved_edge);
            again.driver.true_rad = start;
            again.driver.restart();
            again.make_ready();
            CHECK(std::fabs(again.joint.position_rad() - (again.driver.true_rad - mark)) < 1e-4);
            CHECK(std::fabs(again.joint.edge_error_rad() - moved_edge) < 0.003);
        }
    }
    Bench wrong({}, first.saved);
    wrong.driver.joint.edge_rad = 0.05f + 0.08f;  // half a motor turn off
    wrong.switch_on();
    wrong.joint.set_limits(-1.9f, 1.9f);
    wrong.joint.home();
    wrong.run(40);
    CHECK(wrong.joint.state() == State::FAULT);
}

static void homing_gives_up_safely() {
    Bench old;
    old.driver.answers_raw = false;
    old.switch_on();
    old.joint.set_limits(-1.9f, 1.9f);
    old.joint.home();
    old.run(40);
    CHECK(old.joint.state() == State::FAULT && old.heard("V1.0.6"));

    Bench broken;  // a switch that never changes
    broken.driver.joint.edge_rad = 9;
    broken.driver.wall_above = 1.95;
    broken.switch_on();
    broken.joint.set_limits(-1.9f, 1.9f);
    broken.joint.home();
    broken.run(40);
    CHECK(broken.joint.state() == State::FAULT);
    CHECK(broken.driver.enabled);  // it still holds
}

static void moves_reach_the_target_and_stop() {
    Bench bench;
    bench.make_ready();
    for (float goal : {1.9f, -1.9f, 0.0f, 0.001f, 0.5f}) {
        CHECK(!bench.joint.target(goal, 0));
        bench.lowest = bench.highest = bench.driver.true_rad;
        const double start = bench.driver.true_rad;
        bench.run(4);
        CHECK(std::fabs(bench.joint.position_rad() - goal) < 0.0005);
        CHECK(std::fabs(bench.driver.true_rad - goal) < 0.002);
        CHECK(bench.highest < std::max(start, double(goal)) + 0.002);  // never past it
        CHECK(bench.lowest > std::min(start, double(goal)) - 0.002);
    }
    CHECK(bench.fastest < 1.76 * 1.1 && bench.fastest > 1.76 * 0.9);
    CHECK(bench.joint.refused_moves() == 0);
}

static void a_stream_of_targets_is_followed_closely() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(0, 0);
    bench.run(3);
    double worst = 0, before = 0;
    const double size = 0.8, rate = 2.0;  // 1.6 rad/s at the middle
    bench.run(9, [&](double t) {
        const double start = std::min(t / 3, 1.0);  // fade in
        const double goal = size * start * start * (3 - 2 * start) * std::sin(rate * t);
        const double speed = t == 0 ? 0 : (goal - before) / UPDATE_S;
        before = goal;
        CHECK(!bench.joint.target(float(goal), float(std::clamp(speed, -1.76, 1.76))));
        worst = std::max(worst, std::fabs(bench.driver.true_rad - goal));
    });
    printf("  largest distance to a moving target: %.4f rad\n", worst);
    CHECK(worst < 0.01);
    CHECK(!bench.joint.blocked());
}

static void bad_targets_are_refused_whole() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(0.5f, 0);
    bench.run(3);
    for (float position : {1.93f, -1.93f, NAN, INFINITY}) CHECK(bench.joint.target(position, 0) != nullptr);
    CHECK(bench.joint.target(0, 1.8f) != nullptr);
    CHECK(bench.joint.target(0, NAN) != nullptr);
    bench.run(1);
    CHECK(std::fabs(bench.joint.position_rad() - 0.5) < 0.001);
    CHECK(bench.joint.set_limits(-1, 1) != nullptr);  // not while ready

    Bench narrow;
    narrow.run(0.2);
    CHECK(narrow.joint.set_limits(-2, 1) != nullptr);
    CHECK(narrow.joint.set_limits(1, -1) != nullptr);
    CHECK(narrow.joint.set_limits(NAN, 1) != nullptr);
    narrow.switch_on();
    CHECK(!narrow.joint.set_limits(-0.35f, 1.745f));
    narrow.joint.home();
    narrow.run(30);
    CHECK(narrow.joint.target(-0.36f, 0) != nullptr);
    CHECK(!narrow.joint.target(-0.35f, 0));
}

static void silence_from_the_computer_ends_at_the_last_target() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(-1, 0);
    bench.run(4);
    float goal = -1;
    bench.run(1, [&](double) { bench.joint.target(goal += 1.7f * UPDATE_S, 1.7f); });
    bench.highest = -100;
    bench.run(2);  // nothing more arrives
    printf("  passed the last target by %.4f rad after silence\n", bench.highest - goal);
    CHECK(bench.highest < goal + 0.04);  // it can't stop at once from 1.7 rad/s
    CHECK(std::fabs(bench.joint.position_rad() - goal) < 0.0005);
    CHECK(bench.joint.state() == State::READY);
}

static void a_silent_driver_is_a_fault() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(1.5f, 0);
    bench.run(0.5);
    bench.driver.connected = false;
    int updates = 0;
    while (bench.joint.state() != State::FAULT && updates < 100) {
        bench.run(UPDATE_S);
        updates++;
    }
    CHECK(updates <= 4);
    const double there = bench.driver.true_rad;
    bench.run(1);
    CHECK(bench.driver.true_rad - there < 1.76 * 0.05 + 0.01);  // at most the look-ahead
    CHECK(!bench.joint.position_known());
    bench.driver.connected = true;
    const double here = bench.driver.true_rad;
    bench.run(1);
    CHECK(std::fabs(bench.driver.true_rad - here) < 1e-4);  // doesn't start again by itself
    CHECK(bench.driver.enabled);
    CHECK(bench.joint.target(0, 0) != nullptr);
    CHECK(!bench.joint.clear_fault());
    bench.run(0.5);
    CHECK(bench.joint.state() == State::OFF && !bench.driver.enabled);
    bench.make_ready();
}

static void lost_and_damaged_messages() {
    Bench bench;
    bench.drop_every = 7;
    bench.make_ready();
    bench.joint.target(-1, 0);
    bench.run(4);
    CHECK(std::fabs(bench.driver.true_rad + 1) < 0.002);
    bench.drop_every = 0;
    bench.corrupt = true;
    bench.run(0.1);
    CHECK(bench.joint.state() == State::FAULT && bench.joint.bad_frames() > 0);
}

static void a_blocked_joint_holds_and_waits() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(-1, 0);
    bench.run(4);
    bench.driver.wall_above = 0.2;
    bench.joint.target(1, 0);
    bench.run(1.0);
    CHECK(!bench.joint.blocked());
    bench.run(0.8);
    CHECK(bench.joint.blocked());
    CHECK(bench.joint.state() == State::READY && bench.driver.enabled);
    CHECK(std::fabs(bench.joint.planned_rad() - bench.driver.true_rad) < 0.002);  // stopped pushing
    CHECK(bench.joint.target(0, 0) != nullptr);
    bench.driver.wall_above = 10;
    bench.run(2);
    CHECK(std::fabs(bench.driver.true_rad - 0.2) < 0.002);  // stays when the way is free again
    CHECK(!bench.joint.resume());
    CHECK(!bench.joint.target(1, 0));
    bench.run(3);
    CHECK(std::fabs(bench.driver.true_rad - 1) < 0.002);

    Bench homing;
    homing.driver.true_rad = -1;
    homing.driver.wall_above = -0.5;
    homing.driver.restart();
    homing.switch_on();
    homing.joint.set_limits(-1.9f, 1.9f);
    homing.joint.home();
    homing.run(10);
    CHECK(homing.joint.state() == State::FAULT && homing.driver.enabled);
}

static void a_released_or_restarted_driver_is_a_fault() {
    Bench released;
    released.make_ready();
    released.driver.released = true;
    released.run(0.3);
    CHECK(released.joint.state() == State::FAULT);

    Bench restarted;
    restarted.make_ready();
    restarted.joint.target(1.5f, 0);
    restarted.run(3);
    restarted.driver.restart();
    restarted.run(0.05);
    CHECK(restarted.joint.state() == State::FAULT);
}

static void switching_off() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(1, 0);
    bench.run(0.3);
    CHECK(!bench.joint.switch_off());
    bench.run(0.1);
    CHECK(bench.joint.state() == State::OFF && !bench.driver.enabled);
    const int moves = bench.driver.moves;
    bench.driver.push = -0.05;
    bench.run(1);
    CHECK(bench.driver.moves == moves);
    CHECK(bench.joint.driver_answers());  // readings go on
    bench.make_ready();
    bench.driver.connected = false;
    bench.joint.switch_off();
    bench.run(1);
    CHECK(bench.joint.state() == State::FAULT && bench.heard("emergency stop"));
}

static void silence_test_reports_what_the_driver_did() {
    Bench bench;
    bench.make_ready();
    bench.joint.target(-1, 0);
    bench.run(4);
    bench.joint.target(1, 0);
    bench.run(0.6);
    CHECK(!bench.joint.mute(500));
    const int sent = bench.sent;
    bench.run(0.45);
    CHECK(bench.sent == sent);
    bench.run(0.2);
    CHECK(bench.heard("ended 0.0000 rad from the last target") || bench.heard("ended -0.0000 rad"));
    CHECK(bench.joint.state() == State::READY);
    const double there = bench.driver.true_rad;
    bench.run(1);
    CHECK(std::fabs(bench.driver.true_rad - there) < 0.002);
}

static void text_commands() {
    Bench bench;
    bench.run(0.2);
    for (const char* line : {"nonsense", "limits 1", "limits a b", "target", "target 1 2 3", "on 5", "raw", "raw F5 1",
                             "raw 1 2 3 4 5 6 7 8", "raw zz", "current nan", "mute -5", "stream 500", "bus 9600"}) {
        bench.said.clear();
        bench.type(line);
        CHECK(bench.heard("error "));
    }
    bench.said.clear();
    bench.type("target 0 0");
    CHECK(bench.heard("error target: not ready"));
    bench.type(std::string(500, 'x').c_str());
    CHECK(bench.heard("too long"));
    bench.type("raw 31");
    CHECK(bench.heard("raw 31 "));
    bench.said.clear();
    for (const char* line : {"limits -1.9 1.9", "current 800", "ramp 200", "stream 50", "info", "state", "on"}) bench.type(line);
    CHECK(!bench.heard("error ") && bench.heard("current_ma=800") && bench.heard("state=off"));
    bench.run(0.3);
    bench.type("home");
    bench.run(30);
    bench.said.clear();
    bench.type("target 0.25");
    bench.run(3);
    bench.type("state");
    CHECK(bench.heard("state=ready known=1 position_rad=0.250") || bench.heard("position_rad=0.249"));
    CHECK(!bench.heard("error "));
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
        TEST(messages_match_the_manual), TEST(switching_on_sets_up_the_driver), TEST(a_refused_setting_is_a_fault),
        TEST(homing_finds_the_angle_from_anywhere), TEST(calibration_makes_homing_exact), TEST(homing_gives_up_safely),
        TEST(moves_reach_the_target_and_stop), TEST(a_stream_of_targets_is_followed_closely),
        TEST(bad_targets_are_refused_whole), TEST(silence_from_the_computer_ends_at_the_last_target),
        TEST(a_silent_driver_is_a_fault), TEST(lost_and_damaged_messages), TEST(a_blocked_joint_holds_and_waits),
        TEST(a_released_or_restarted_driver_is_a_fault), TEST(switching_off),
        TEST(silence_test_reports_what_the_driver_did), TEST(text_commands),
    };
    int passed = 0;
    for (const auto& test : tests) {
        current_test = test.name;
        const int before = failures;
        test.run();
        passed += failures == before;
        printf("%s %s\n", failures == before ? "passed" : "FAILED", test.name);
    }
    printf("%d of %d tests passed\n", passed, int(sizeof tests / sizeof tests[0]));
    return failures > 0;
}
