// SPDX-License-Identifier: GPL-3.0-or-later
// Play mode players: which gamepad drives which Switch player (declarations and the rules in include/nxrt/play.h).
// The input source asks at every poll (hid sampling thread), the F1 page reads the result and changes the choices (main thread), and the
// rumble path asks for a pad's seat (main thread): one mutex, nothing held across a call out except the ini write of a setter.
#include "nxrt/play.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <utility>

#include "nxrt/config.h"
#include "nxrt/log.h"

namespace nxrt::play {
namespace {

constexpr size_t kMaxPads = 16;

struct Players {
    std::mutex mu;
    bool enabled = false;
    bool loaded = false;
    bool multi = false;
    int keyboard = 1;                        // 1-based, 0 = off
    std::string want[kMaxPlayers];           // "auto", "none" or a gamepad key
    // gamepads seated on their own: SDL instance id -> seat, kept until the pad goes away or the seat is given to something else.
    // proven: the pad has had input, so it is a device somebody holds (an idle virtual pad never is).
    struct Sticky { uint32_t id = 0; int seat = -1; bool proven = false; } sticky[kMaxPads];
    // the last assignment, for player_of_pad and the page
    size_t n = 0;
    uint32_t ids[kMaxPads] = {};
    std::string keys[kMaxPads];
    int seats[kMaxPads] = {};
};
Players& pl() {
    static Players p;
    return p;
}

std::string seat_key(int player) {
    char k[8];
    std::snprintf(k, sizeof k, "p%d", player + 1);
    return k;
}

// Caller holds mu.
void load_locked(Players& p) {
    if (p.loaded) return;
    p.loaded = true;
    p.multi = config_get_str("players", "mode", "multi") != "single";
    const std::string kb = config_get_str("players", "keyboard", "1");
    p.keyboard = (kb == "off" || kb == "none" || kb == "0") ? 0 : std::clamp(std::atoi(kb.c_str()), 1, kMaxPlayers);
    for (int i = 0; i < kMaxPlayers; ++i) {
        p.want[i] = config_get_str("players", seat_key(i).c_str(), "auto");
        if (p.want[i].empty()) p.want[i] = "auto";
    }
}

void save(const char* key, const std::string& value) {
    std::string err;
    if (!config_write("players", key, value, &err)) NXLOG_W("play", "cannot save [players] %s to nxrt.ini: %s", key, err.c_str());
    else NXLOG_I("play", "[players] %s -> %s saved to nxrt.ini", key, value.c_str());
}

void copy_str(char* dst, size_t cap, const std::string& s) {
    std::snprintf(dst, cap, "%s", s.c_str());
}

}  // namespace

void players_enable(bool on) {
    Players& p = pl();
    std::lock_guard<std::mutex> lk(p.mu);
    p.enabled = on;
}

bool players_enabled() {
    Players& p = pl();
    std::lock_guard<std::mutex> lk(p.mu);
    return p.enabled;
}

void players_assign(const GamepadInfoRef* list, size_t n, const bool* active, PlayerAssign* out) {
    Players& p = pl();
    std::lock_guard<std::mutex> lk(p.mu);
    load_locked(p);
    n = std::min(n, kMaxPads);
    PlayerAssign a;
    a.multi = p.enabled && p.multi;
    a.keyboard_seat = a.multi ? p.keyboard - 1 : 0;

    // a key per device: its name, and "name #2" ... for further devices of the same name, in list order
    std::string keys[kMaxPads];
    for (size_t i = 0; i < n; ++i) {
        int same = 1;
        for (size_t j = 0; j < i; ++j)
            if (!std::strcmp(list[j].name, list[i].name)) ++same;
        keys[i] = list[i].name[0] ? list[i].name : "Gamepad";
        if (same > 1) keys[i] += " #" + std::to_string(same);
    }

    if (!a.multi) {
        // every gamepad drives player 1
        for (size_t i = 0; i < n; ++i) a.seat[i] = 0;
        a.seated[0] = n > 0;
        for (Players::Sticky& s : p.sticky) s = {};
    } else {
        bool taken[kMaxPlayers] = {};
        for (size_t i = 0; i < n; ++i) a.seat[i] = -1;
        // 1. players with a chosen device (the seat is kept for it while it is unplugged), and players closed to gamepads
        for (int s = 0; s < kMaxPlayers; ++s) {
            if (p.want[s] == "auto") continue;
            taken[s] = true;
            if (p.want[s] == "none") continue;
            for (size_t i = 0; i < n; ++i)
                if (a.seat[i] < 0 && keys[i] == p.want[s]) {
                    a.seat[i] = s;
                    break;
                }
        }
        // 2. gamepads that joined earlier keep their seat
        for (Players::Sticky& s : p.sticky) {
            if (s.seat < 0) continue;
            size_t i = 0;
            while (i < n && list[i].id != s.id) ++i;
            if (i == n || a.seat[i] >= 0 || taken[s.seat]) {
                s = {};
                continue;
            }
            a.seat[i] = s.seat;
            taken[s.seat] = true;
        }
        // 3. a gamepad without a seat takes the lowest free player as soon as it is there: a game may only look for its players'
        //    controllers when it starts (Kirby Air Riders took a second pad that was connected at start and ignored one that joined later)
        for (size_t i = 0; i < n; ++i) {
            if (a.seat[i] >= 0) continue;
            int s = 0;
            while (s < kMaxPlayers && taken[s]) ++s;
            if (s == kMaxPlayers) break;
            for (Players::Sticky& st : p.sticky)
                if (st.seat < 0) {
                    st.id = list[i].id;
                    st.seat = s;
                    a.seat[i] = s;
                    taken[s] = true;
                    NXLOG_I("play", "players: %s joined as player %d", keys[i].c_str(), s + 1);
                    break;
                }
        }
        // 4. a gamepad's first input moves it ahead of gamepads that never had any: a virtual pad that answers every poll with zeros
        //    (it can enumerate before the real one) ends up behind the pads people hold
        for (Players::Sticky& st : p.sticky) {
            if (st.seat < 0 || st.proven) continue;
            size_t i = 0;
            while (i < n && list[i].id != st.id) ++i;
            if (i == n || !active[i]) continue;
            st.proven = true;
            Players::Sticky* low = nullptr;
            for (Players::Sticky& o : p.sticky)
                if (o.seat >= 0 && !o.proven && o.seat < st.seat && (!low || o.seat < low->seat)) low = &o;
            if (!low) continue;
            size_t j = 0;
            while (j < n && list[j].id != low->id) ++j;
            std::swap(st.seat, low->seat);
            a.seat[i] = st.seat;
            if (j < n) a.seat[j] = low->seat;
            NXLOG_I("play", "players: %s has input and moves up to player %d (an idle gamepad held that seat)", keys[i].c_str(), st.seat + 1);
        }
        for (size_t i = 0; i < n; ++i)
            if (a.seat[i] >= 0) a.seated[a.seat[i]] = true;
    }

    p.n = n;
    for (size_t i = 0; i < n; ++i) {
        p.ids[i] = list[i].id;
        p.keys[i] = keys[i];
        p.seats[i] = a.seat[i];
    }
    if (out) *out = a;
}

int player_of_pad(uint32_t id) {
    Players& p = pl();
    std::lock_guard<std::mutex> lk(p.mu);
    for (size_t i = 0; i < p.n; ++i)
        if (p.ids[i] == id) return p.seats[i];
    return -1;
}

PlayersStatus players_status() {
    Players& p = pl();
    std::lock_guard<std::mutex> lk(p.mu);
    load_locked(p);
    PlayersStatus s;
    s.enabled = p.enabled;
    s.multi = p.multi;
    s.keyboard_player = p.keyboard;
    for (int i = 0; i < kMaxPlayers; ++i) copy_str(s.seat[i].want, sizeof s.seat[i].want, p.want[i]);
    s.pad_count = static_cast<int>(p.n);
    for (size_t i = 0; i < p.n; ++i) {
        copy_str(s.pads[i].key, sizeof s.pads[i].key, p.keys[i]);
        s.pads[i].player = p.seats[i];
        // single mode seats every pad on player 1: the page shows the first one there
        if (p.seats[i] >= 0 && p.seats[i] < kMaxPlayers && !s.seat[p.seats[i]].pad[0])
            copy_str(s.seat[p.seats[i]].pad, sizeof s.seat[p.seats[i]].pad, p.keys[i]);
    }
    return s;
}

void players_set_multi(bool multi) {
    Players& p = pl();
    {
        std::lock_guard<std::mutex> lk(p.mu);
        load_locked(p);
        p.multi = multi;
    }
    save("mode", multi ? "multi" : "single");
}

void players_set_keyboard(int player) {
    Players& p = pl();
    player = std::clamp(player, 0, kMaxPlayers);
    {
        std::lock_guard<std::mutex> lk(p.mu);
        load_locked(p);
        p.keyboard = player;
    }
    save("keyboard", player ? std::to_string(player) : std::string("off"));
}

void players_set_seat(int player, const char* want) {
    if (player < 0 || player >= kMaxPlayers || !want || !*want) return;
    Players& p = pl();
    std::string cleared[kMaxPlayers];
    {
        std::lock_guard<std::mutex> lk(p.mu);
        load_locked(p);
        const std::string w = want;
        // one device, one player: choosing it here takes it away from the player that had it
        if (w != "auto" && w != "none")
            for (int i = 0; i < kMaxPlayers; ++i)
                if (i != player && p.want[i] == w) {
                    p.want[i] = "auto";
                    cleared[i] = "auto";
                }
        p.want[player] = w;
        // the seats that joined on their own are dealt again around the new choice
        for (Players::Sticky& s : p.sticky)
            if (s.seat == player) s = {};
    }
    for (int i = 0; i < kMaxPlayers; ++i)
        if (!cleared[i].empty()) save(seat_key(i).c_str(), cleared[i]);
    save(seat_key(player).c_str(), want);
}

}  // namespace nxrt::play
