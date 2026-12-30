#pragma once

#include "board.hpp"
#include "eval.hpp"

#include <atomic>
#include <cstdint>

namespace rohu {

struct SearchOptions {
    // Fast-Tier search options
    int hash_mb = 8;
    bool use_tt = true;
    bool use_pvs = true;
    bool use_aspiration = true;
    bool use_nmp = true;
    bool use_futility = true;
    bool use_lmr = true;

    // Smart-Tier options
    bool use_fragility = false;
    double fragility_weight = 40.0;     // lambda_F (cp per unit dF)
    double fragility_threshold = 0.25;  // F_total tipping-point threshold
    bool use_fragility_time = false;     // Dynamic clock budgeting from F_total
    bool use_adaptive_lmr = true;       // Fragility-adaptive LMR scaling
    bool use_softmin = false;            // Root Softmin cliff selector
    bool use_shannon = false;          // Root reply concentration, independent of Softmin
    bool interval_entropy = false;
    bool selective_entropy = false;
    bool incremental_graph = false;
    bool graph_tactics = false;
    bool adaptive_entropy = false;
    bool dynamic_graph = false;
    bool reuse_replies = true;        // Reuse ply-one search results for Shannon
    bool graph_order = false;
    bool graph_extend = false;
    double shannon_weight = 15.0;      // Maximum bonus in centipawns
    double softmin_gamma = 0.30;        // Base risk-blending weight (score-gated)
    double softmin_tau = 40.0;          // Base Boltzmann temperature (cp)
    int softmin_k = 4;                  // Top-k root candidate moves
    int softmin_j = 4;                  // Top-j opponent replies per candidate
    int softmin_window_cp = 50;         // Max cp below best move to consider
};

struct SearchLimits {
#ifdef ROHU_G8
    bool dynamic_stop = false, trace_steps = false;
    double root_voc = 0, root_entropy = 0;
    int stop_scale = 1000;
#endif
    // Optional quiet root ordering hints indexed by from * 64 + to.
    const int* root_order = nullptr;
    int max_depth = MAX_PLY - 1;
    std::int64_t movetime_ms = -1;
    std::int64_t time_left_ms = -1;
    std::int64_t inc_ms = 0;
    int movestogo = 0;
    std::uint64_t max_nodes = 0;
    bool infinite = false;
    const std::atomic<bool>* cancel = nullptr;
};

struct SearchResult {
    Move best_move = MOVE_NULL;
    int score = 0;
    int depth = 0;
    std::uint64_t nodes = 0;
};

namespace search {

void init();
void write_line(const std::string& line);
void clear_tables();
void set_hash_size_mb(int mb);
void set_options(const SearchOptions& opts);
const SearchOptions& options();

SearchResult go(Board& board, const SearchLimits& limits, bool print_uci = true);

} // namespace search

} // namespace rohu
