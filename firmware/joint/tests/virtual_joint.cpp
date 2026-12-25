// The joint firmware with a simulated driver, in real time. It reads the same text commands as the control
// board, from standard input. The bench check uses it for a rehearsal without hardware.
#include <chrono>
#include <cstdio>
#include <iostream>
#include <mutex>
#include <string>
#include <thread>

#include "console.h"
#include "fake_driver.h"

struct VirtualBoard : Board {
    FakeDriver driver;
    Joint* joint = nullptr;
    Console* console = nullptr;
    bool bus_at_1m = true;
    void send(const mks::Frame& frame) override {
        for (const mks::Frame& reply : driver.take(frame, bus_at_1m)) {
            console->show(reply);
            joint->receive(reply);
        }
    }
    void save(const Calibration&) override {}
    void say(const char* text) override {
        puts(text);
        fflush(stdout);
    }
    bool set_bus_rate(uint32_t bits_per_s) override {
        bus_at_1m = bits_per_s == 1000000;
        return true;
    }
    int output_counts() override { return int(std::lround((driver.true_rad + 4) * 4096 / 6.283185307)) % 4096; }
    void hang() override { say("note a real board restarts here"); }
};

int main() {
    const JointConfig config;
    VirtualBoard board;
    board.driver.joint.edge_rad = 0.02f;  // a little off, like a real one
    board.driver.at_1m = false;           // as delivered
    board.driver.restart();
    Joint joint(config, board, {});
    Console console(joint, board, config);
    board.joint = &joint;
    board.console = &console;

    std::mutex lock;
    std::string typed;
    std::thread([&] {
        std::string line;
        while (std::getline(std::cin, line)) {
            const std::lock_guard<std::mutex> hold(lock);
            // Two commands that only the simulation knows
            if (line == "wall on") board.driver.wall_above = board.driver.true_rad + 0.1;
            else if (line == "wall off") board.driver.wall_above = 10;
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
        joint.update();
        console.update(tick * 5);
        for (int i = 0; i < 5; i++) board.driver.step(0.001);
    }
}
