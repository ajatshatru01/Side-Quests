#include "tt.hpp"
#include "eval.hpp"

#include <algorithm>
#include <cstring>

namespace rohu {

TranspositionTable::TranspositionTable() {
    resize_mb(8);
}

void TranspositionTable::resize_mb(int size_mb) {
    int clamped_mb = std::max(1, std::min(size_mb, 64));
    std::size_t bytes = static_cast<std::size_t>(clamped_mb) * 1024ULL * 1024ULL;
    std::size_t target_entries = bytes / sizeof(TTEntry);

    // Largest power of two <= target_entries
    std::size_t count = 1;
    while ((count << 1) <= target_entries) {
        count <<= 1;
    }

    entries_.assign(count, TTEntry{});
    mask_ = count - 1;
    generation_ = 0;
}

void TranspositionTable::clear() {
    std::fill(entries_.begin(), entries_.end(), TTEntry{});
    generation_ = 0;
}

int TranspositionTable::score_to_tt(int score, int ply) {
    if (score >= eval::MATE_BOUND) return score + ply;
    if (score <= -eval::MATE_BOUND) return score - ply;
    return score;
}

int TranspositionTable::score_from_tt(int score, int ply) {
    if (score >= eval::MATE_BOUND) return score - ply;
    if (score <= -eval::MATE_BOUND) return score + ply;
    return score;
}

bool TranspositionTable::probe(Key key, TTEntry& out) const {
    const TTEntry& e = entries_[key & mask_];
    if (e.flag() != TT_NONE && e.key == key) {
        out = e;
        return true;
    }
    return false;
}

void TranspositionTable::store(Key key, int depth, int score, TTFlag flag, Move best_move, int ply) {
    TTEntry& e = entries_[key & mask_];

    bool same_key = (e.flag() != TT_NONE && e.key == key);
    bool keep_exact = same_key && (e.gen() == generation_) && (e.flag() == TT_EXACT)
                      && (flag != TT_EXACT) && (depth < static_cast<int>(e.depth));
    bool replace = !keep_exact && (
                    (e.flag() == TT_NONE)
                 || (e.gen() != generation_)
                 || (flag == TT_EXACT && (!same_key || e.flag() != TT_EXACT))
                 || (depth >= static_cast<int>(e.depth) - (same_key ? 2 : 0)));

    if (!replace) return;

    // Preserve previous best move for the same position if the new entry has no best move
    std::uint32_t stored_move = best_move.raw();
    if (stored_move == 0 && same_key) {
        stored_move = e.move;
    }

    int tt_score = score_to_tt(score, ply);
    e.key = key;
    e.move = stored_move;
    e.score = static_cast<std::int16_t>(std::max(-eval::INF_SCORE, std::min(eval::INF_SCORE, tt_score)));
    e.depth = static_cast<std::int8_t>(std::max(-1, std::min(127, depth)));
    e.flag_gen = static_cast<std::uint8_t>((flag & 0x03) | (generation_ << 2));
}

int TranspositionTable::hashfull() const {
    std::size_t sample = std::min<std::size_t>(1000, entries_.size());
    if (sample == 0) return 0;
    int used = 0;
    for (std::size_t i = 0; i < sample; ++i) {
        if (entries_[i].flag() != TT_NONE && entries_[i].gen() == generation_) {
            ++used;
        }
    }
    return static_cast<int>((used * 1000ULL) / sample);
}

} // namespace rohu
