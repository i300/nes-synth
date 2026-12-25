// Model of the TL16C550C as this board uses it: FIFO, divisor, line status, interrupt, loopback.
// Written from the TI datasheet (SLLS177). Time is in seconds.
#pragma once
#include <cstdint>
#include <cmath>
#include <deque>

struct Uart {
    double clock = 8e6;
    bool present = true;
    // statistics
    long overruns = 0, empty_reads = 0, bad_frames = 0; size_t deepest = 0;

    uint8_t ier = 0, fcr = 0, lcr = 0, mcr = 0, scr = 0xFF, dll = 0, dlm = 0, err = 0;
    struct Rx { uint8_t data, err; };
    std::deque<Rx> rx;
    std::deque<uint8_t> tx;
    double tx_done = -1; uint8_t tx_shift = 0;
    double last_rx = 0;

    double baud() const { int d = dll | dlm << 8; return d ? clock / 16 / d : 0; }
    size_t depth() const { return fcr & 1 ? 16 : 1; }
    size_t trigger() const { static const int t[] = {1, 4, 8, 14}; return fcr & 1 ? t[fcr >> 6] : 1; }

    void receive(uint8_t data, uint8_t e, double now) {
        last_rx = now;
        if (e) bad_frames++;
        if (rx.size() >= depth()) { err |= 2; overruns++; return; }
        rx.push_back({data, e});
        if (rx.size() > deepest) deepest = rx.size();
    }
    // A byte sent by a MIDI device has just ended on the input pin.
    void line_byte(uint8_t data, bool damaged, double line_baud, double now) {
        if (!present || mcr & 0x10 || clock == 0) return;             // loopback disconnects the pin
        bool wrong = damaged || (lcr & 0x3F) != 3 || std::fabs(baud() / line_baud - 1) > 0.045;
        receive(wrong ? data ^ 0x55 : data, wrong ? 8 : 0, now);
    }
    void run(double now) {
        if (!present || clock == 0) return;
        if (tx_done >= 0 && now >= tx_done) {
            if (mcr & 0x10) receive(tx_shift, 0, tx_done);
            tx_done = -1;
        }
        if (tx_done < 0 && !tx.empty() && baud() > 0) {
            tx_shift = tx.front(); tx.pop_front();
            tx_done = now + 11.5 / baud();                              // up to 1.5 bits before the start bit
        }
    }
    bool interrupt(double now) const {
        if (!present) return false;
        bool line = err || (!rx.empty() && rx.front().err);
        bool timeout = fcr & 1 && !rx.empty() && now - last_rx > 40 / baud();
        return (ier & 1 && (rx.size() >= trigger() || timeout)) || (ier & 4 && line)
            || (ier & 2 && tx.empty());
    }
    uint8_t read(int reg, uint8_t bus) {
        if (!present) return bus;
        switch (reg) {
        case 0:
            if (lcr & 0x80) return dll;
            if (rx.empty()) { empty_reads++; return 0; }
            { uint8_t d = rx.front().data; rx.pop_front(); return d; }
        case 1: return lcr & 0x80 ? dlm : ier;
        case 2: return (fcr & 1 ? 0xC0 : 0) | (rx.empty() ? 1 : 4);
        case 3: return lcr;
        case 4: return mcr;
        case 5: {
            uint8_t v = !rx.empty() | err | (rx.empty() ? 0 : rx.front().err)
                      | (tx.empty() ? 0x20 : 0) | (tx.empty() && tx_done < 0 ? 0x40 : 0);
            for (auto &b : rx) if (b.err && fcr & 1) v |= 0x80;
            err = 0; if (!rx.empty()) rx.front().err = 0;               // reading clears them
            return v; }
        case 6: return 0;
        default: return scr;
        }
    }
    void write(int reg, uint8_t v) {
        if (!present) return;
        switch (reg) {
        case 0: if (lcr & 0x80) dll = v; else if (tx.size() < depth()) tx.push_back(v); break;
        case 1: if (lcr & 0x80) dlm = v; else ier = v & 15; break;
        case 2:
            if ((v ^ fcr) & 1) { rx.clear(); tx.clear(); }
            if (v & 1) { if (v & 2) rx.clear(); if (v & 4) tx.clear(); fcr = v & 0xC9; }
            else fcr = 0;
            break;
        case 3: lcr = v; break;
        case 4: mcr = v & 0x3F; break;
        case 7: scr = v; break;
        }
    }
};
