// The text commands that arrive over USB, one per line. Listed in the README.
#pragma once

#include "joint.h"

class Board : public Outside {  // what the commands need besides the joint
public:
    virtual bool set_bus_rate(uint32_t bits_per_s) = 0;
    virtual int output_counts() = 0;  // AS5600 on the joint's output, 0 to 4095, or -1
    virtual void hang() = 0;          // test: stop working, so that the watchdog restarts the board
};

class Console {
public:
    Console(Joint& joint, Board& board, const JointConfig& config);

    void take(char letter);               // each character that arrives
    void update(uint32_t time_ms);        // 200 times a second, after Joint::update
    void show(const mks::Frame& frame);   // every message from the bus

private:
    void run(char* line);
    void answer(const char* command, const char* problem);
    void send_state();
    void send_info();

    Joint& joint_;
    Board& board_;
    JointConfig config_;
    char line_[96];
    unsigned length_ = 0;
    bool too_long_ = false;
    uint32_t time_ms_ = 0;
    unsigned stream_every_ = 0;  // updates between two state lines, 0 for none
    unsigned tick_ = 0;
    int show_for_ = 0;           // updates for which replies to a raw message are shown
    uint8_t show_code_ = 0;
    char text_[320];
};
