#pragma once

#include "types.hpp"

#include <cstddef>
#include <cstdint>
#include <vector>

namespace rohu {

enum TTFlag : std::uint8_t {
    TT_NONE  = 0,
    TT_EXACT = 1,
    TT_ALPHA = 2, // Upper bound (fail-low)
    TT_BETA  = 3  // Lower bound (fail-high)
};

struct TTEntry {
    Key key = 0;               // 8 bytes
    std::uint32_t move = 0;    // 4 bytes (Move::raw())
    std::int16_t score = 0;    // 2 bytes
    std::int8_t depth = -1;    // 1 byte
    std::uint8_t flag_gen = 0; // 1 byte: bits 0..1 = TTFlag, bits 2..7 = generation (0..63)

    TTFlag flag() const { return static_cast<TTFlag>(flag_gen & 0x03); }
    std::uint8_t gen() const { return static_cast<std::uint8_t>(flag_gen >> 2); }
    Move best_move() const { return Move(move); }
};

static_assert(sizeof(TTEntry) == 16, "TTEntry must remain 16 bytes for tight cache density");

class TranspositionTable {
public:
    TranspositionTable();

    // Resizes the table to the largest power-of-two <= size_mb megabytes (min 1 MB).
    void resize_mb(int size_mb);
    void clear();
    void new_search() { generation_ = static_cast<std::uint8_t>((generation_ + 1) & 0x3F); }

    bool probe(Key key, TTEntry& out) const;
    void store(Key key, int depth, int score, TTFlag flag, Move best_move, int ply);

    // Converts a stored score back to search-relative score using current ply.
    static int score_from_tt(int score, int ply);
    static int score_to_tt(int score, int ply);

    // Approximate table fill in per-mille (0..1000) for UCI info hashfull.
    int hashfull() const;
    std::size_t entry_count() const { return entries_.size(); }
    int size_mb() const { return static_cast<int>((entries_.size() * sizeof(TTEntry)) / (1024 * 1024)); }

private:
    std::vector<TTEntry> entries_;
    std::size_t mask_ = 0;
    std::uint8_t generation_ = 0;
};

} // namespace rohu
