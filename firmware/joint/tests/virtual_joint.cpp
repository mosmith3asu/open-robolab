// The joint firmware with a simulated joint, in real time. It reads the same text commands as the control
// board, from standard input. The bench check uses it for a rehearsal without hardware.
#include <chrono>
#include <cstdio>
#include <iostream>
#include <mutex>
#include <string>
#include <thread>

#include "console.h"
#include "fake_joint.h"

struct VirtualBoard : Board {
    FakeJoint real;
    bool stepped = false;
    void enable_driver(bool on) override { real.enable(on); }
    void free_windings(bool on) override { real.short_windings(!on); }
    void step(const Steps& steps) override {
        real.step(steps);
        stepped = true;
    }
    void save(const Calibration&) override {}
    void say(const char* text) override {
        puts(text);
        fflush(stdout);
    }
    void hang() override { say("note a real board restarts here"); }
};

int main() {
    const JointConfig config;
    VirtualBoard board;
    board.real.built.edge_rad = 0.02f;  // a little off, like a real one
    board.real.slack_rad = 0.007;       // 0.4 degrees, the estimate for the test joint
    Joint joint(config, board, {});
    Console console(joint, board, config);

    std::mutex lock;
    std::string typed;
    std::thread([&] {
        std::string line;
        while (std::getline(std::cin, line)) {
            const std::lock_guard<std::mutex> hold(lock);
            // Commands that only the simulation knows
            if (line == "wall on") board.real.wall_above = board.real.true_rad + 0.1;
            else if (line == "wall off") board.real.wall_above = 10;
            else if (line == "supply off") board.real.supply_v = 0;
            else if (line == "supply on") board.real.supply_v = 24;
            else typed += line + "\n";
        }
        std::_Exit(0);
    }).detach();

    const auto start = std::chrono::steady_clock::now();
    for (uint32_t tick = 1;; tick++) {
        std::this_thread::sleep_until(start + std::chrono::milliseconds(5) * tick);
        const std::lock_guard<std::mutex> hold(lock);
        for (char letter : typed) console.take(letter);
        typed.clear();
        board.stepped = false;
        joint.update(board.real.read());
        if (!board.stepped) board.real.step(Steps{});
        console.update(tick * 5);
    }
}
