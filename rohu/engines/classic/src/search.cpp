#include "search.hpp"
#include "eval.hpp"
#include "fragility.hpp"
#include "movegen.hpp"
#include "tt.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#ifdef ROHU_G8
#include "stopping.hpp"
#endif

namespace rohu {
namespace search {

namespace {

using Clock = std::chrono::steady_clock;

constexpr int MVV_LVA_VALUES[PIECE_TYPE_NB] = { 0, 100, 320, 330, 500, 900, 10000 };
constexpr int FUTILITY_MARGIN[4] = { 0, 120, 250, 420 };
constexpr int MAX_HISTORY = 16384;

constexpr int SCORE_TT_MOVE  = 2000000;
constexpr int SCORE_CAPTURE  = 1000000;
constexpr int SCORE_PROMO    = 950000;
constexpr int SCORE_KILLER_1 = 900000;
constexpr int SCORE_KILLER_2 = 890000;

int g_lmr_table[64][64];
TranspositionTable g_tt;
SearchOptions g_options;

// Persistent heuristic tables (aged between searches, cleared on ucinewgame)
Move g_killers[MAX_PLY][2]{};
int g_history[COLOR_NB][SQUARE_NB][SQUARE_NB]{};

void init_lmr_table() {
    for (int d = 0; d < 64; ++d) {
        for (int m = 0; m < 64; ++m) {
            if (d < 3 || m < 4) {
                g_lmr_table[d][m] = 0;
            } else {
                double r = 0.75 + std::log(static_cast<double>(d)) * std::log(static_cast<double>(m)) / 2.25;
                int ri = static_cast<int>(r);
                g_lmr_table[d][m] = std::max(0, std::min(ri, d - 1));
            }
        }
    }
}

int lmr_reduction(int depth, int move_index) {
    int d = std::min(depth, 63);
    int m = std::min(move_index, 63);
    return g_lmr_table[d][m];
}

void age_history() {
    for (int c = 0; c < COLOR_NB; ++c) {
        for (int from = 0; from < SQUARE_NB; ++from) {
            for (int to = 0; to < SQUARE_NB; ++to) {
                g_history[c][from][to] /= 2;
            }
        }
    }
}

void update_history(Color c, Move m, int bonus) {
    int& entry = g_history[c][m.from()][m.to()];
    int clamped = std::max(-MAX_HISTORY, std::min(MAX_HISTORY, bonus));
    entry += clamped - (entry * std::abs(clamped)) / MAX_HISTORY;
}

bool is_passed_push_to_near_promo(const Board& board, Move m) {
    Piece p = board.piece_on(m.from());
    if (piece_type(p) != PAWN) return false;
    int to_rank = rank_of(m.to());
    return (piece_color(p) == WHITE) ? (to_rank >= 6) : (to_rank <= 1);
}

int score_move(const Board& board, Move m, Move tt_move, int ply) {
    if (!tt_move.is_null() && m == tt_move) return SCORE_TT_MOVE;

    if (m.is_capture()) {
        PieceType victim = m.is_en_passant() ? PAWN : piece_type(board.piece_on(m.to()));
        PieceType attacker = piece_type(board.piece_on(m.from()));
        return SCORE_CAPTURE + MVV_LVA_VALUES[victim] * 10 - MVV_LVA_VALUES[attacker];
    }
    if (m.is_promotion()) {
        return SCORE_PROMO + MVV_LVA_VALUES[m.promotion_type()];
    }
    if (ply >= 0 && ply < MAX_PLY) {
        if (m == g_killers[ply][0]) return SCORE_KILLER_1;
        if (m == g_killers[ply][1]) return SCORE_KILLER_2;
    }
    return g_history[board.side_to_move()][m.from()][m.to()];
}

void pick_best_move(MoveList& list, int scores[], int start_idx) {
    int best_idx = start_idx;
    int best_score = scores[start_idx];
    for (int i = start_idx + 1; i < list.count; ++i) {
        if (scores[i] > best_score) {
            best_score = scores[i];
            best_idx = i;
        }
    }
    if (best_idx != start_idx) {
        std::swap(list[start_idx], list[best_idx]);
        std::swap(scores[start_idx], scores[best_idx]);
    }
}

struct RootLine {
    Move move;
    int score;
    std::vector<int> replies;
    std::vector<unsigned char> uncertain;
    int bounds;
};

struct SearchContext {
#ifdef ROHU_G8
    stopping::Monitor monitor;
#endif
    const int* root_order = nullptr;
    Square own_pivot = SQ_NONE, enemy_pivot = SQ_NONE;
    int ordered = 0, extended = 0;
    bool entropy_active = false;
    double root_delta = 0, entropy_threshold = 0;
    int root_tactics = 0, source_hits = 0, report_hits = 0;
    struct ChildGraph { Move move; double delta; int tactics; };
    std::unique_ptr<fragility::GraphCache> graph;
    std::vector<ChildGraph> children;
    int reuse_margin = 0, bounds = 0;
    std::vector<int> replies;
    std::vector<unsigned char> uncertain;
    std::vector<RootLine> lines;
    Clock::time_point start_time;
    std::int64_t time_budget_ms = -1;
    std::uint64_t max_nodes = 0;
    std::uint64_t nodes = 0;
    bool stopped = false;
    const std::atomic<bool>* cancel = nullptr;
    SearchOptions opts;

    // Closed-loop Smart-Tier control computed at root
    int lmr_frag_delta = 0;

    // Triangular Principal Variation table
    Move pv_table[MAX_PLY][MAX_PLY]{};
    int pv_length[MAX_PLY]{};
    Move prev_pv[MAX_PLY]{};
    int prev_pv_length = 0;

    bool check_time() {
        if (cancel && cancel->load(std::memory_order_relaxed)) stopped = true;
        if (stopped) return true;
        if (max_nodes > 0 && nodes >= max_nodes) {
            stopped = true;
            return true;
        }
        if (time_budget_ms >= 0 && (nodes == 1 || (nodes & 255) == 0)) {
            auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(
                               Clock::now() - start_time)
                               .count();
            if (elapsed >= time_budget_ms) {
                stopped = true;
                return true;
            }
        }
        return false;
    }

    std::int64_t elapsed_ms() const {
        return std::chrono::duration_cast<std::chrono::milliseconds>(
                   Clock::now() - start_time)
            .count();
    }
};

std::int64_t allocate_time_ms(const SearchLimits& limits, double fragility_mult) {
    if (limits.infinite) return -1;
    if (limits.movetime_ms >= 0) return limits.movetime_ms;
    if (limits.time_left_ms < 0) return -1;

    int moves_to_go = (limits.movestogo > 0) ? limits.movestogo : 30;
    double base_budget = static_cast<double>(limits.time_left_ms) / static_cast<double>(moves_to_go)
                       + (static_cast<double>(limits.inc_ms) * 3.0) / 4.0;
    std::int64_t budget = static_cast<std::int64_t>(base_budget * fragility_mult);
    std::int64_t max_safe = limits.time_left_ms - 50;
    if (max_safe < 10) max_safe = std::max<std::int64_t>(1, limits.time_left_ms / 2);
    return std::max<std::int64_t>(1, std::min(budget, max_safe));
}

bool has_legal_move(Board& board) {
    MoveList moves;
    movegen::generate_pseudo_legal(board, moves, false);
    for (int i = 0; i < moves.count; ++i) {
        if (board.make_move(moves[i])) {
            board.unmake_move(moves[i]);
            return true;
        }
    }
    return false;
}

bool drawn(Board& board) {
    if (board.insufficient_material() || board.is_repetition()) return true;
    // A mating move ends the game before the fifty-move claim.
    return board.halfmove_clock() >= 100 && (!board.in_check() || has_legal_move(board));
}

int qsearch(Board& board, SearchContext& ctx, int alpha, int beta, int ply) {
    if (ply > 0 && drawn(board)) {
        return 0;
    }

    ++ctx.nodes;
    if (ctx.check_time()) return 0;

    if (ply >= MAX_PLY - 1) return eval::evaluate(board);

    int orig_alpha = alpha;
    Key key = board.hash_key();
    Move tt_move = MOVE_NULL;

    if (ctx.opts.use_tt) {
        TTEntry entry;
        if (g_tt.probe(key, entry)) {
            tt_move = entry.best_move();
            int tt_score = TranspositionTable::score_from_tt(entry.score, ply);
            if (entry.depth >= 0) {
                if (entry.flag() == TT_EXACT) return tt_score;
                if (entry.flag() == TT_BETA && tt_score >= beta) return tt_score;
                if (entry.flag() == TT_ALPHA && tt_score <= alpha) return tt_score;
            }
        }
    }

    bool in_check = board.in_check();
    int best_score = -eval::INF_SCORE;

    if (!in_check) {
        if (!has_legal_move(board)) return 0; // stalemate before stand pat
        int stand_pat = eval::evaluate(board);
        if (stand_pat >= beta) return beta;
        best_score = stand_pat;
        if (stand_pat > alpha) alpha = stand_pat;
    }

    MoveList list;
    movegen::generate_pseudo_legal(board, list, !in_check);

    int scores[MAX_MOVES];
    for (int i = 0; i < list.count; ++i) {
        scores[i] = score_move(board, list[i], tt_move, -1);
    }

    int legal_moves = 0;
    Move best_move = MOVE_NULL;

    for (int i = 0; i < list.count; ++i) {
        pick_best_move(list, scores, i);
        Move m = list[i];

        if (!board.make_move(m)) continue;
        ++legal_moves;

        int score = -qsearch(board, ctx, -beta, -alpha, ply + 1);
        board.unmake_move(m);

        if (ctx.stopped) return 0;

        if (score > best_score) {
            best_score = score;
            best_move = m;
        }
        if (score > alpha) {
            alpha = score;
            if (alpha >= beta) break;
        }
    }

    if (in_check && legal_moves == 0) {
        return -eval::MATE_SCORE + ply;
    }

    if (ctx.opts.use_tt && !ctx.stopped) {
        TTFlag flag = TT_EXACT;
        if (best_score <= orig_alpha) flag = TT_ALPHA;
        else if (best_score >= beta) flag = TT_BETA;
        g_tt.store(key, 0, best_score, flag, best_move, ply);
    }

    return best_score;
}

int negamax(Board& board, SearchContext& ctx, int depth, int alpha, int beta, int ply, bool allow_null) {
    ctx.pv_length[ply] = ply;
    if (ctx.reuse_margin) {
        if (ply == 0) ctx.lines.clear(); // discard failed aspiration attempts
        if (ply == 1) {
            ctx.replies.clear(); // keep only the last PVS search of each child
            ctx.bounds = 0;
            ctx.uncertain.clear();
        }
    }

    if (depth <= 0 || ply >= MAX_PLY - 1) {
        return qsearch(board, ctx, alpha, beta, ply);
    }

    if (ply > 0 && drawn(board)) return 0;

    bool pv_node = (beta - alpha) > 1;
    int orig_alpha = alpha;

    ++ctx.nodes;
    if (ctx.check_time()) return 0;

    Key key = board.hash_key();
    Move tt_move = MOVE_NULL;

    if (ctx.opts.use_tt) {
        TTEntry entry;
        if (g_tt.probe(key, entry)) {
            tt_move = entry.best_move();
            if (!pv_node && ply > 0 && entry.depth >= depth) {
                int tt_score = TranspositionTable::score_from_tt(entry.score, ply);
                if (entry.flag() == TT_EXACT) return tt_score;
                if (entry.flag() == TT_BETA && tt_score >= beta) return tt_score;
                if (entry.flag() == TT_ALPHA && tt_score <= alpha) return tt_score;
            }
        }
    }

    if (tt_move.is_null() && ply < ctx.prev_pv_length) {
        tt_move = ctx.prev_pv[ply];
    }

    bool in_check = board.in_check();
    int effective_depth = depth + (in_check && ply < MAX_PLY - 2 ? 1 : 0);

    int static_eval = in_check ? -eval::INF_SCORE : eval::evaluate(board);

    // Null Move Pruning (guarded against checks, PV nodes, low material/pawn endgames, mate scores)
    if (ctx.opts.use_nmp && allow_null && !pv_node && !in_check && effective_depth >= 3
        && std::abs(beta) < eval::MATE_BOUND
        && board.has_non_pawn_material(board.side_to_move())
        && static_eval >= beta) {
        int reduction = 2 + (effective_depth >= 6 ? 1 : 0);
        board.make_null_move();
        int nmp_score = -negamax(board, ctx, effective_depth - 1 - reduction,
                                 -beta, -beta + 1, ply + 1, false);
        board.unmake_null_move();

        if (ctx.stopped) return 0;
        if (nmp_score >= beta) {
            return (nmp_score >= eval::MATE_BOUND) ? beta : nmp_score;
        }
    }

    bool can_futility_prune = ctx.opts.use_futility
                           && !pv_node
                           && !in_check
                           && effective_depth <= 3
                           && std::abs(alpha) < eval::MATE_BOUND
                           && std::abs(beta) < eval::MATE_BOUND
                           && (static_eval + FUTILITY_MARGIN[effective_depth] <= alpha);

    MoveList list;
    movegen::generate_pseudo_legal(board, list, false);

    int scores[MAX_MOVES];
    for (int i = 0; i < list.count; ++i) {
        scores[i] = score_move(board, list[i], tt_move, ply);
        if (ply == 0 && ctx.root_order && scores[i] < SCORE_KILLER_2)
            scores[i] += ctx.root_order[list[i].from() * 64 + list[i].to()];
        if (ply == 0 && ctx.opts.graph_order && list[i] != tt_move) {
            // Retain hash, promotion and killer priority. Prefer captures of
            // attacked pivots and quiet escapes of our own attacked pivot.
            if (list[i].is_capture() && list[i].to() == ctx.enemy_pivot) {
                scores[i] += 1200;
                ++ctx.ordered;
            } else if (list[i].from() == ctx.own_pivot && scores[i] <= MAX_HISTORY) {
                scores[i] += 1500;
                ++ctx.ordered;
            }
        }
    }

    Color us = board.side_to_move();
    Move quiet_tried[MAX_MOVES];
    int quiet_tried_count = 0;

    int legal_moves = 0;
    int best_score = -eval::INF_SCORE;
    Move best_move = MOVE_NULL;

    for (int i = 0; i < list.count; ++i) {
        pick_best_move(list, scores, i);
        Move m = list[i];

        bool is_tactical = m.is_capture() || m.is_promotion();
        bool is_killer = (ply < MAX_PLY) && (m == g_killers[ply][0] || m == g_killers[ply][1]);
        bool near_promo = is_passed_push_to_near_promo(board, m);

        if (!board.make_move(m)) continue;
        ++legal_moves;

        bool gives_check = board.in_check();

        if (can_futility_prune && legal_moves > 1 && !is_tactical && !is_killer
            && !near_promo && !gives_check) {
            board.unmake_move(m);
            continue;
        }

        int score = 0;
        int next_depth = effective_depth - 1;
        if (ply == 0 && ctx.opts.graph_extend && depth >= 3 && !in_check &&
            !gives_check && m.is_capture() && m.to() == ctx.enemy_pivot) {
            ++next_depth; // one extra ply at most, never stack with a check
            ++ctx.extended;
        }
        // A small wider root window permits exact scores for close alternatives.
        // Keep the real alpha for minimax, TT bounds and cutoff decisions.
        const int saved_alpha = alpha;
#ifdef ROHU_G8
        const auto before_child = ctx.nodes;
#endif
        if (ply == 0 && ctx.reuse_margin && depth >= 3)
            alpha = std::max(-eval::INF_SCORE, alpha - ctx.reuse_margin);
        bool reduced_only = false;

        if (!ctx.opts.use_pvs || legal_moves == 1) {
            score = -negamax(board, ctx, next_depth, -beta, -alpha, ply + 1, true);
        } else {
            // Late Move Reductions (LMR) with fragility-adaptive modulation
            int r = 0;
            if (ctx.opts.use_lmr && effective_depth >= 3 && legal_moves >= 4
                && !in_check && !gives_check && !is_tactical && !is_killer && !near_promo) {
                r = lmr_reduction(effective_depth, legal_moves);
                if (pv_node && r > 0) --r;

                if (ctx.opts.use_adaptive_lmr) {
                    if (ctx.lmr_frag_delta < 0) {
                        r = std::max(0, r - 1);
                    } else if (ctx.lmr_frag_delta > 0 && !pv_node
                               && legal_moves >= 8 && effective_depth >= 4) {
                        r = std::min(next_depth, r + 1);
                    }
                }
            }

            int reduced_depth = std::max(0, next_depth - r);
            score = -negamax(board, ctx, reduced_depth, -alpha - 1, -alpha, ply + 1, true);

            reduced_only = r > 0 && score <= alpha;
            if (score > alpha && r > 0) {
                score = -negamax(board, ctx, next_depth, -alpha - 1, -alpha, ply + 1, true);
            }

            if (score > alpha && score < beta) {
                score = -negamax(board, ctx, next_depth, -beta, -alpha, ply + 1, true);
            }
        }

        board.unmake_move(m);
        if (ctx.stopped) return 0;

#ifdef ROHU_G8
        if (ply==0) ctx.monitor.add(m,ctx.nodes-before_child);
#endif
        if (ctx.entropy_active && ply == 1 && pv_node && score < beta) {
            // From the root's perspective, a fail-low for the opponent is a
            // lower bound. Give it the maximum plausible probability. Reduced
            // probes supply no full-depth bound, so treat them as tied for best.
            if (score <= alpha) ++ctx.bounds;
            if (ctx.opts.interval_entropy) ctx.uncertain.push_back(score <= alpha);
            ctx.replies.push_back(reduced_only ? -eval::INF_SCORE : -score);
        }
        if (ctx.reuse_margin && ply == 0 && depth >= 3 && score > alpha && score < beta) {
            for (int& v : ctx.replies) v = std::max(v, score);
            ctx.lines.push_back({m, score, ctx.replies, ctx.uncertain, ctx.bounds});
        }
        alpha = saved_alpha;
        if (score > best_score) {
            best_score = score;
            best_move = m;

            ctx.pv_table[ply][ply] = m;
            for (int next = ply + 1; next < ctx.pv_length[ply + 1]; ++next) {
                ctx.pv_table[ply][next] = ctx.pv_table[ply + 1][next];
            }
            ctx.pv_length[ply] = ctx.pv_length[ply + 1];
        }

        if (score > alpha) alpha = score;

        if (alpha >= beta) {
            if (!is_tactical && ply < MAX_PLY) {
                if (g_killers[ply][0] != m) {
                    g_killers[ply][1] = g_killers[ply][0];
                    g_killers[ply][0] = m;
                }
                int bonus = effective_depth * effective_depth;
                update_history(us, m, bonus);
                for (int q = 0; q < quiet_tried_count; ++q) {
                    update_history(us, quiet_tried[q], -bonus);
                }
            }
            break;
        }

        if (!is_tactical) {
            quiet_tried[quiet_tried_count++] = m;
        }
    }

    if (legal_moves == 0) {
        return in_check ? (-eval::MATE_SCORE + ply) : 0;
    }

    if (ctx.opts.use_tt && !ctx.stopped) {
        TTFlag flag = TT_EXACT;
        if (best_score <= orig_alpha) flag = TT_ALPHA;
        else if (best_score >= beta) flag = TT_BETA;
        g_tt.store(key, depth, best_score, flag, best_move, ply);
    }

    return best_score;
}

// Numerically stable Boltzmann Softmin cliff margin (>= 0):
//   Softmin_tau(v) - v_min = -tau * ln( (1/j) * sum_i exp(-(v_i - v_min) / tau) )
double compute_cliff_margin(const std::vector<int>& values, double tau) {
    if (values.size() < 2 || tau <= 0.0) return 0.0;
    int v_min = *std::min_element(values.begin(), values.end());
    double sum = 0.0;
    for (int v : values) {
        double diff = static_cast<double>(v - v_min);
        sum += std::exp(-diff / tau);
    }
    double mean = sum / static_cast<double>(values.size());
    if (mean <= 0.0) return 0.0;
    return std::max(0.0, -tau * std::log(mean));
}

// Values are in root centipawns, so the opponent prefers smaller values.
// Shifting by the minimum keeps at least one weight at 1 even near mate.
struct ReplyEntropy {
    double bits = 0.0;
    double concentration = 0.0;
    double lower = 0.0;
};

ReplyEntropy reply_entropy(const std::vector<int>& values, double tau) {
    if (values.size() < 2 || tau <= 0) return {}; // no choice to get wrong
    const int low = *std::min_element(values.begin(), values.end());
    double z = 0, weighted_gap = 0;
    for (int value : values) {
        double gap = (value - low) / tau;
        double weight = std::exp(-gap);
        z += weight;
        weighted_gap += weight * gap;
    }
    double h = std::log(z) + weighted_gap / z;
    return {h / std::log(2.0), std::max(0.0, std::min(1.0, 1.0 - h / std::log(values.size())))};
}

// Exact scores fix Boltzmann weights. A lower bound on a root score
// permits any weight in [0, exp(-gap)]. Maximize H by assigning the free
// weights a common value, clamped by their individual upper limits.
ReplyEntropy entropy_interval(const RootLine& line, double tau) {
    const auto n = line.replies.size();
    if (n < 2) return {};
    std::vector<double> gaps;
    double z = 0, moment = 0, zmax = 0;
    for (std::size_t i = 0; i < n; ++i) {
        double gap = (line.replies[i] - line.score) / tau;
        double weight = std::exp(-gap);
        zmax += weight;
        if (line.uncertain[i]) gaps.push_back(gap);
        else {
            z += weight;
            moment += weight * gap;
        }
    }
    if (z < 1.0) return {std::log2(double(n)), 0, 0};
    // H = log Z + moment/Z, with nonnegative gaps and a fixed best reply.
    const double lower = (std::log(z) + moment / zmax) / std::log(2.0);
    std::sort(gaps.rbegin(), gaps.rend());
    std::size_t free = gaps.size();
    for (double gap : gaps) {
        if (gap <= moment / z) break;
        double weight = std::exp(-gap);
        z += weight;
        moment += weight * gap;
        --free;
    }
    double common_gap = moment / z;
    double max_bits = std::log2(double(n));
    double upper = std::min(max_bits, (std::log(z + free * std::exp(-common_gap))
                                      + common_gap) / std::log(2.0));
    // Use only guaranteed concentration, discounted by interval width.
    double confidence = 1.0 - std::max(0.0, upper - lower) / max_bits;
    return {upper, std::max(0.0, 1.0 - upper / max_bits) * confidence, lower};
}

struct RerankTelemetry {
    bool interval = false, dynamic = false;
    int tactics = 0;
    ReplyEntropy entropy;
    int reused = 0, bounds = 0;
    bool shannon = false;
    bool ran = false;
    bool changed_move = false;
    Move original_move = MOVE_NULL;
    Move chosen_move = MOVE_NULL;
    int chosen_score = 0;
    double chosen_cliff = 0.0;
    double chosen_df = 0.0;
    double gamma_eff = 0.0;
    double tau_eff = 0.0;
    int candidates = 0;
};

// Called only when an iteration finishes. No extra search, including on timeout.
RerankTelemetry select_reused(Board& board, SearchContext& ctx, Move best, int score) {
    RerankTelemetry info;
    if (std::abs(score) >= eval::MATE_BOUND) return info;
    for (const auto& line : ctx.lines)
        if (line.score >= score - ctx.reuse_margin && line.score <= score) ++info.candidates;
    if (info.candidates < 2) return {};
    info.dynamic = ctx.opts.dynamic_graph || ctx.opts.graph_tactics;
    info.interval = ctx.entropy_active && ctx.opts.interval_entropy;
    const double gate = std::tanh(score / std::max(50.0, eval::entropy_options().scale));
    info.tau_eff = std::max(5.0, ctx.opts.softmin_tau * (1.0 - 0.5 * gate));
    const double cap = std::min(double(ctx.reuse_margin), ctx.opts.shannon_weight) * std::min(1.0, 1.0 - gate);
    info.original_move = info.chosen_move = best;
    double top = -eval::INF_SCORE;
    bool found_best = false;
    for (const auto& line : ctx.lines) {
        if (line.score < score - ctx.reuse_margin || line.score > score) continue;
        if (line.move == best) found_best = true;
        info.reused += static_cast<int>(line.replies.size());
        info.bounds += line.bounds;
        ReplyEntropy entropy;
        if (ctx.entropy_active)
            entropy = info.interval ? entropy_interval(line, info.tau_eff)
                                    : reply_entropy(line.replies, info.tau_eff);
        double change = 0;
        int tactical = 0;
        if (info.dynamic) {
            if (ctx.check_time()) return {};
            auto prior = std::find_if(ctx.children.begin(), ctx.children.end(),
                [&](const SearchContext::ChildGraph& child) { return child.move == line.move; });
            if (prior != ctx.children.end()) {
                change = prior->delta;
                tactical = prior->tactics;
                ++ctx.report_hits;
            } else {
                Color us = board.side_to_move();
                if (!board.make_move(line.move)) return {};
                auto child = fragility::analyze(board, us, nullptr, ctx.graph.get(), ctx.opts.graph_tactics);
                board.unmake_move(line.move);
                change = child.delta - ctx.root_delta;
                tactical = child.tactical - ctx.root_tactics;
                ctx.source_hits += child.reused_sources;
                if (ctx.graph) ctx.children.push_back({line.move, change, tactical});
            }
        }
        double graph_bonus = ctx.opts.dynamic_graph ?
            std::max(-6.0, std::min(6.0, ctx.opts.fragility_weight * change)) : 0;
        double value = line.score + cap * entropy.concentration + graph_bonus
                     + std::max(-6, std::min(6, tactical));
        if (value > top || (value == top && line.move == best)) {
            top = value;
            info.tactics = tactical;
            info.chosen_df = change;
            info.chosen_move = line.move;
            info.chosen_score = line.score;
            info.entropy = entropy;
        }
    }
    if (!found_best || (!info.dynamic && !info.reused)) return {};
    info.shannon = ctx.entropy_active && info.reused > 0;
    info.ran = true;
    info.changed_move = info.chosen_move != best;
    return info;
}

RerankTelemetry rerank_root(Board& board,
                            SearchContext& main_ctx,
                            int best_depth,
                            Move best_move,
                            int best_score,
                            const MoveList& legal) {
    RerankTelemetry info;
    info.original_move = best_move;
    info.chosen_move = best_move;

    const SearchOptions& opts = main_ctx.opts;
    if (main_ctx.check_time()) return info;
    const bool shannon = opts.use_shannon && opts.shannon_weight > 0;
    if (!shannon && !opts.use_softmin && !opts.use_fragility) return info;
    if (best_depth < 3 || legal.count < 2) return info;
    if (std::abs(best_score) >= eval::MATE_BOUND) return info;

    // Respect clock safety: only re-rank if enough time remains
    std::int64_t hard_cap_ms = -1;
    if (main_ctx.time_budget_ms >= 0) {
        std::int64_t spent = main_ctx.elapsed_ms();
        std::int64_t remaining = main_ctx.time_budget_ms - spent;
        if (remaining < (shannon ? 3 : 15)) return info;
        hard_cap_ms = main_ctx.time_budget_ms;
    }

    SearchContext sub_ctx;
    sub_ctx.cancel = main_ctx.cancel;
    sub_ctx.start_time = main_ctx.start_time;
    sub_ctx.time_budget_ms = hard_cap_ms;
    sub_ctx.max_nodes = main_ctx.max_nodes;
    sub_ctx.nodes = main_ctx.nodes;
    sub_ctx.opts = opts;
    sub_ctx.lmr_frag_delta = main_ctx.lmr_frag_delta;

    Color root_side = board.side_to_move();

    // Score-adaptive risk parameters (gamma -> 0 when winning; higher when equal/behind)
    double s_gate = std::max(50.0, eval::entropy_options().scale);
    double th = std::tanh(static_cast<double>(best_score) / s_gate);
    double gamma_eff = opts.use_softmin
        ? std::max(0.0, std::min(0.85, opts.softmin_gamma * (1.0 - th)))
        : 0.0;
    double tau_eff = std::max(5.0, opts.softmin_tau * std::max(0.5, std::min(1.5, 1.0 - 0.5 * th)));

    info.gamma_eff = gamma_eff;
    info.tau_eff = tau_eff;

    // Step 1: Fast shallow screen of all root moves to identify top candidate pool
    int screen_depth = std::max(1, best_depth - 2);
    struct Candidate {
        Move move;
        int score;
    };
    std::vector<Candidate> screened;
    screened.reserve(static_cast<std::size_t>(legal.count));

    for (int i = 0; i < legal.count; ++i) {
        Move m = legal[i];
        if (m == best_move) {
            screened.push_back({ m, best_score });
            continue;
        }
        if (!board.make_move(m)) continue;
        int sc = -negamax(board, sub_ctx, screen_depth - 1,
                          -eval::INF_SCORE, eval::INF_SCORE, 1, true);
        board.unmake_move(m);
        if (sub_ctx.stopped) {
            main_ctx.nodes = sub_ctx.nodes;
            return info;
        }
        screened.push_back({ m, sc });
    }

    std::sort(screened.begin(), screened.end(),
              [](const Candidate& a, const Candidate& b) { return a.score > b.score; });

    // Step 2: Verify up to top-k candidates at authoritative `best_depth` inside window
    int verify_depth = best_depth - 1 + (board.in_check() ? 1 : 0);
    int target_k = std::max(2, std::min(opts.softmin_k, 8));
    int pool_limit = std::min(static_cast<int>(screened.size()), std::max(target_k * 2, 6));
    int lo = best_score - opts.softmin_window_cp - 1;
    int hi = best_score + opts.softmin_window_cp + 1;

    std::vector<Candidate> verified;
    verified.push_back({ best_move, best_score });

    for (int i = 0; i < pool_limit && static_cast<int>(verified.size()) < target_k; ++i) {
        Move m = screened[static_cast<std::size_t>(i)].move;
        if (m == best_move) continue;

        if (!board.make_move(m)) continue;
        int sc = -negamax(board, sub_ctx, verify_depth, -hi, -lo, 1, true);
        if (!sub_ctx.stopped && sc >= hi) {
            sc = -negamax(board, sub_ctx, verify_depth, -eval::INF_SCORE, -lo, 1, true);
        }
        board.unmake_move(m);

        if (sub_ctx.stopped) {
            main_ctx.nodes = sub_ctx.nodes;
            return info;
        }

        if (sc >= best_score - opts.softmin_window_cp && std::abs(sc) < eval::MATE_BOUND) {
            verified.push_back({ m, sc });
        }
    }

    if (verified.size() < 2) {
        main_ctx.nodes = sub_ctx.nodes;
        return info;
    }

    // Only reward narrow defenses among near-equal verified alternatives.
    info.shannon = shannon;
    const double bonus_cap = std::min(opts.shannon_weight, double(opts.softmin_window_cp))
                           * std::min(1.0, 1.0 - th);
    int reply_depth = std::max(1, best_depth - 3);
    int top_j = std::max(2, std::min(opts.softmin_j, 8));
    double lambda_f = opts.use_fragility ? opts.fragility_weight : 0.0;

    double best_composite = -1e18;
    Move chosen = best_move;
    double chosen_cliff = 0.0;
    double chosen_df = 0.0;

    for (const auto& cand : verified) {
        if (!board.make_move(cand.move)) continue;

        double df = 0.0;
        if (opts.use_fragility) {
            fragility::FragilityReport cf = fragility::analyze(board, root_side);
            df = cf.delta; // F_them - F_us from root player's perspective
        }

        double cliff = 0.0;
        ReplyEntropy entropy;
        if (shannon || gamma_eff > 0.0) {
            MoveList opp_moves;
            movegen::generate_legal(board, opp_moves);
            std::vector<int> reply_scores;
            reply_scores.reserve(static_cast<std::size_t>(opp_moves.count));

            bool forced_loss = false;
            for (int r = 0; r < opp_moves.count; ++r) {
                Move rm = opp_moves[r];
                if (!board.make_move(rm)) continue;
                int v_mr = negamax(board, sub_ctx, reply_depth - 1,
                                   -eval::INF_SCORE, eval::INF_SCORE, 2, true);
                board.unmake_move(rm);
                if (sub_ctx.stopped) {
                    board.unmake_move(cand.move);
                    main_ctx.nodes = sub_ctx.nodes;
                    return info;
                }
                if (v_mr <= -eval::MATE_BOUND) {
                    forced_loss = true;
                    break;
                }
                reply_scores.push_back(v_mr);
            }

            if (forced_loss) {
                board.unmake_move(cand.move);
                continue;
            }

            if (shannon) entropy = reply_entropy(reply_scores, tau_eff);
            if (gamma_eff > 0.0) {
                std::sort(reply_scores.begin(), reply_scores.end()); // Worst for us first
                if (static_cast<int>(reply_scores.size()) > top_j)
                    reply_scores.resize(static_cast<std::size_t>(top_j));
                cliff = compute_cliff_margin(reply_scores, tau_eff);
            }
        }

        board.unmake_move(cand.move);

        double composite = static_cast<double>(cand.score)
                         + bonus_cap * entropy.concentration
                         + gamma_eff * cliff
                         + lambda_f * df;

        if (composite > best_composite) {
            best_composite = composite;
            chosen = cand.move;
            info.chosen_score = cand.score;
            info.entropy = entropy;
            chosen_cliff = cliff;
            chosen_df = df;
        }
    }

    main_ctx.nodes = sub_ctx.nodes;
    info.ran = true;
    info.candidates = static_cast<int>(verified.size());
    info.chosen_move = chosen;
    info.chosen_cliff = chosen_cliff;
    info.chosen_df = chosen_df;
    info.changed_move = (chosen != best_move);
    return info;
}

void print_uci_info(const SearchContext& ctx, int depth, int score) {
    std::int64_t ms = ctx.elapsed_ms();
    std::uint64_t nps = (ms > 0) ? (ctx.nodes * 1000ULL / static_cast<std::uint64_t>(ms)) : ctx.nodes;

    std::ostringstream out;
    out << "info depth " << depth;
    if (score >= eval::MATE_BOUND) {
        int plies = eval::MATE_SCORE - score;
        int moves = (plies + 1) / 2;
        out << " score mate " << moves;
    } else if (score <= -eval::MATE_BOUND) {
        int plies = eval::MATE_SCORE + score;
        int moves = (plies + 1) / 2;
        out << " score mate -" << moves;
    } else {
        out << " score cp " << score;
    }

    out << " nodes " << ctx.nodes
              << " nps " << nps
              << " hashfull " << g_tt.hashfull()
              << " time " << ms
              << " pv";

    for (int i = 0; i < ctx.pv_length[0]; ++i) {
        out << ' ' << ctx.pv_table[0][i].to_uci();
    }
    write_line(out.str());
}

void print_telemetry(const fragility::FragilityReport& rf,
                     const eval::EntropyMetrics& ent,
                     double time_mult,
                     int lmr_delta,
                     const RerankTelemetry& rerank, const SearchContext& ctx) {
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(3);
    oss << "info string rohu"
        << " F=" << rf.total
        << " (us=" << rf.f_us
        << " them=" << rf.f_them
        << " dF=" << (rf.delta >= 0.0 ? "+" : "") << rf.delta << ")"
        << " H=" << std::setprecision(2) << ent.h_fast
        << " (M=" << ent.opp_mobility << " T=" << ent.tension_pairs << ")";

    if (rf.pivot_them.sq != SQ_NONE) {
        oss << " pivot=" << piece_to_char(rf.pivot_them.piece)
            << "@" << square_to_string(rf.pivot_them.sq)
            << "(" << std::setprecision(3) << rf.pivot_them.centrality
            << (rf.pivot_them.attacked ? ",atk" : ",safe") << ")";
    }

    oss << " tmult=" << std::setprecision(2) << time_mult
        << " lmr_d=" << (lmr_delta > 0 ? "+" : "") << lmr_delta;

    oss << " ordered=" << ctx.ordered << " extended=" << ctx.extended;
    if (ctx.opts.adaptive_entropy) oss << " Hgate=" << std::setprecision(3) << ctx.entropy_threshold;
    if (ctx.graph) oss << " srcHits=" << ctx.source_hits << " graphHits=" << ctx.report_hits;
    if (rerank.ran) {
        oss << " cliff=" << std::setprecision(1) << rerank.chosen_cliff << "cp"
            << " g=" << std::setprecision(2) << rerank.gamma_eff
            << " tau=" << std::setprecision(0) << rerank.tau_eff
            << " k=" << rerank.candidates
            << " dFm=" << std::setprecision(3) << (rerank.chosen_df >= 0.0 ? "+" : "") << rerank.chosen_df;
        if (rerank.dynamic && ctx.opts.graph_tactics) oss << " tactics=" << rerank.tactics;
        if (rerank.dynamic) oss << " graphChange=" << rerank.chosen_df;
        if (rerank.interval) oss << " Hmin=" << rerank.entropy.lower << " Hmax=" << rerank.entropy.bits;
        if (rerank.shannon) {
            oss << " Hreply=" << rerank.entropy.bits << "bits"
                << " concentration=" << rerank.entropy.concentration
                << " reused=" << rerank.reused << " bounds=" << rerank.bounds;
        }
        if (rerank.changed_move) {
            oss << " rerank=" << rerank.original_move.to_uci()
                << "->" << rerank.chosen_move.to_uci();
        }
    }

    write_line(oss.str());
}

} // namespace

void write_line(const std::string& line) {
    // isready can arrive while the search worker is emitting a PV.
    static std::atomic_flag busy = ATOMIC_FLAG_INIT;
    while (busy.test_and_set(std::memory_order_acquire)) {}
    std::cout << line << '\n' << std::flush;
    busy.clear(std::memory_order_release);
}

void init() {
    eval::init();
    init_lmr_table();
    g_tt.resize_mb(g_options.hash_mb);
    clear_tables();
}

void clear_tables() {
    g_tt.clear();
    std::memset(g_killers, 0, sizeof(g_killers));
    std::memset(g_history, 0, sizeof(g_history));
}

void set_hash_size_mb(int mb) {
    g_options.hash_mb = std::max(1, std::min(mb, 64));
    g_tt.resize_mb(g_options.hash_mb);
}

void set_options(const SearchOptions& opts) {
    bool resize = (opts.hash_mb != g_options.hash_mb);
    g_options = opts;
    if (resize) {
        set_hash_size_mb(opts.hash_mb);
    }
}

const SearchOptions& options() {
    return g_options;
}

SearchResult go(Board& board, const SearchLimits& limits, bool print_uci) {
    SearchContext ctx;
    ctx.cancel = limits.cancel;
    ctx.root_order = limits.root_order;
    ctx.start_time = Clock::now();
    ctx.opts = g_options;
    if (ctx.opts.adaptive_entropy) ctx.opts.selective_entropy = true;
    const bool compare_graph = ctx.opts.dynamic_graph || ctx.opts.graph_tactics;
    if (compare_graph && ctx.opts.incremental_graph)
        ctx.graph = std::make_unique<fragility::GraphCache>();
    ctx.max_nodes = limits.max_nodes;

    // The optional legacy selectors use their own verification procedure.
    if (ctx.opts.use_shannon && ctx.opts.reuse_replies && !ctx.opts.use_softmin &&
        !ctx.opts.use_fragility && ctx.opts.shannon_weight > 0) {
        ctx.reuse_margin = std::min(ctx.opts.softmin_window_cp, int(ctx.opts.shannon_weight));
    }

    // Smart-Tier root diagnostics (computed once per move — microseconds)
    fragility::FragilityReport root_frag;
    double time_mult = 1.0;
    if (ctx.opts.use_fragility || ctx.opts.use_fragility_time || ctx.opts.use_adaptive_lmr ||
        ctx.opts.graph_order || ctx.opts.graph_extend || compare_graph || ctx.opts.selective_entropy) {
        root_frag = fragility::analyze(board, board.side_to_move(), ctx.graph.get(), nullptr, ctx.opts.graph_tactics);

        auto pivot = [](const fragility::PivotInfo& p) {
            return p.attacked && p.centrality >= 0.05 && piece_type(p.piece) != KING ? p.sq : SQ_NONE;
        };
        ctx.own_pivot = pivot(root_frag.pivot_us);
        ctx.enemy_pivot = pivot(root_frag.pivot_them);
        if (ctx.opts.use_fragility_time) {
            double thresh = std::max(0.05, ctx.opts.fragility_threshold);
            double ratio = root_frag.total / thresh;
            time_mult = std::min(1.25, 0.90 + 0.10 * ratio);
        }
        if (ctx.opts.use_adaptive_lmr) {
            if (root_frag.total >= ctx.opts.fragility_threshold) {
                ctx.lmr_frag_delta = -1; // Soften LMR at structural tipping points
            } else if (root_frag.total <= ctx.opts.fragility_threshold * 0.35) {
                ctx.lmr_frag_delta = +1; // Reduce more aggressively in calm positions
            }
        }
    }

    ctx.root_delta = root_frag.delta;
    ctx.root_tactics = root_frag.tactical;
    ctx.entropy_threshold = ctx.opts.fragility_threshold;
    if (ctx.opts.adaptive_entropy) {
        // Lower the gate in developed middlegames, raise it in sparse endings
        // and when the unscaled clock allocation leaves little search time.
        int pieces = popcount(board.occupancy_all());
        double phase = pieces <= 12 ? 1.40 : (pieces <= 26 ? 0.70 : 1.0);
        auto slice = allocate_time_ms(limits, 1.0);
        double pressure = slice < 0 ? 1.0 : (slice < 25 ? 1.8 : (slice < 60 ? 1.25 : 1.0));
        ctx.entropy_threshold *= phase * pressure;
    }
    if (ctx.opts.selective_entropy && root_frag.total < ctx.entropy_threshold)
        ctx.reuse_margin = 0;
    ctx.entropy_active = ctx.reuse_margin > 0;
    if (compare_graph && !ctx.opts.use_softmin && !ctx.opts.use_fragility &&
        (!ctx.opts.use_shannon || ctx.opts.reuse_replies))
        ctx.reuse_margin = std::max(ctx.reuse_margin, std::min(ctx.opts.dynamic_graph && ctx.opts.graph_tactics ? 24 : 12, ctx.opts.softmin_window_cp));
    ctx.time_budget_ms = allocate_time_ms(limits, time_mult);

    g_tt.new_search();
    age_history();
    std::memset(g_killers, 0, sizeof(g_killers));

    SearchResult result;
    MoveList legal;
    movegen::generate_legal(board, legal);
    if (legal.count == 0) {
        if (print_uci) write_line("bestmove 0000");
        return result;
    }
    result.best_move = legal[0];
#ifdef ROHU_G8
    ctx.monitor.moves=&legal;
#endif

    if (drawn(board)) {
        if (print_uci) {
            write_line("info depth 0 score cp 0 nodes 0 pv " + result.best_move.to_uci());
            write_line("bestmove " + result.best_move.to_uci());
        }
        return result;
    }

    int max_d = std::min(limits.max_depth, MAX_PLY - 1);
    int prev_score = 0;
    RerankTelemetry rerank;

    for (int d = 1; d <= max_d; ++d) {
        int score = 0;

        if (ctx.opts.use_aspiration && d >= 4 && std::abs(prev_score) < eval::MATE_BOUND) {
            int delta = 35;
            int alpha = std::max(-eval::INF_SCORE, prev_score - delta);
            int beta = std::min(eval::INF_SCORE, prev_score + delta);

            for (;;) {
                score = negamax(board, ctx, d, alpha, beta, 0, true);
                if (ctx.stopped) break;

                if (score <= alpha) {
                    beta = (alpha + beta) / 2;
                    alpha = std::max(-eval::INF_SCORE, score - delta);
                    delta *= 2;
                    if (delta > 500 || std::abs(score) >= eval::MATE_BOUND) alpha = -eval::INF_SCORE;
                } else if (score >= beta) {
                    beta = std::min(eval::INF_SCORE, score + delta);
                    delta *= 2;
                    if (delta > 500 || std::abs(score) >= eval::MATE_BOUND) beta = eval::INF_SCORE;
                } else {
                    break;
                }
            }
        } else {
            score = negamax(board, ctx, d, -eval::INF_SCORE, eval::INF_SCORE, 0, true);
        }

        if (ctx.stopped) {
            break;
        }

        if (ctx.pv_length[0] > 0 && !ctx.pv_table[0][0].is_null()) {
            result.best_move = ctx.pv_table[0][0];
            result.score = score;
            result.depth = d;
            prev_score = score;
            if (ctx.reuse_margin) rerank = select_reused(board, ctx, result.best_move, score);

            ctx.prev_pv_length = ctx.pv_length[0];
            for (int i = 0; i < ctx.prev_pv_length; ++i) {
                ctx.prev_pv[i] = ctx.pv_table[0][i];
            }
        }
        result.nodes = ctx.nodes;

        if (print_uci) {
            print_uci_info(ctx, d, result.score);
        }

        if (!limits.infinite && (result.score >= eval::MATE_BOUND || result.score <= -eval::MATE_BOUND)) {
            break;
        }
#ifdef ROHU_G8
        if (limits.dynamic_stop || limits.trace_steps) {
            ctx.monitor.update(limits,result,d,ctx.elapsed_ms());
        }
        if (limits.dynamic_stop && d>=4 && ctx.time_budget_ms>=10) {
            if (ctx.elapsed_ms() >= ctx.monitor.deadline) {
                ctx.monitor.decision=1;
                break;
            }
            continue;
        }
#endif
        if (ctx.time_budget_ms >= 0 && ctx.elapsed_ms() >= ctx.time_budget_ms / 2 && d >= 1) {
            break;
        }
    }

    // Smart-Tier root Softmin + directional fragility re-ranking
    if (!ctx.reuse_margin && !(ctx.opts.selective_entropy && ctx.opts.use_shannon &&
        ctx.opts.reuse_replies && !ctx.opts.use_softmin && !ctx.opts.use_fragility))
        rerank = rerank_root(board, ctx, result.depth, result.best_move, result.score, legal);
    if (rerank.ran && rerank.changed_move) {
        result.best_move = rerank.chosen_move;
        result.score = rerank.chosen_score;
        ctx.pv_table[0][0] = result.best_move;
        ctx.pv_length[0] = 1;
        if (print_uci) print_uci_info(ctx, result.depth, result.score);
    }
    result.nodes = ctx.nodes;

    if (print_uci) {
        if (ctx.opts.use_fragility || ctx.opts.use_softmin || ctx.opts.use_shannon ||
            ctx.opts.use_adaptive_lmr || ctx.opts.use_fragility_time || ctx.opts.graph_order ||
            ctx.opts.graph_extend || compare_graph || eval::entropy_options().enabled) {
            eval::EntropyMetrics ent = eval::compute_entropy(board);
            print_telemetry(root_frag, ent, time_mult, ctx.lmr_frag_delta, rerank, ctx);
        }
#ifdef ROHU_G8
        if (limits.trace_steps || limits.dynamic_stop)
            ctx.monitor.report(result);
#endif
#if defined(ROHU_STUDY02) || defined(ROHU_G8)
        write_line("info string totalnodes " + std::to_string(result.nodes));
#endif
        write_line("bestmove " + result.best_move.to_uci());
    }
    return result;
}

} // namespace search
} // namespace rohu
