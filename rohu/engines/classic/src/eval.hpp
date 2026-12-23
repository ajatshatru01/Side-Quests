#pragma once

#include "types.hpp"

#include <array>
#include <string>

namespace rohu {

class Board;

namespace eval {

constexpr int INF_SCORE  = 32000;
constexpr int MATE_SCORE = 31000;
constexpr int MATE_BOUND = 30000;

// Exact linear Texel feature layout (800 weights, White perspective before tempo).
//  0..4   : MG piece values (P, N, B, R, Q)
//  5..9   : EG piece values (P, N, B, R, Q)
// 10..11  : Bishop pair (MG, EG)
// 12..13  : Doubled pawn (MG, EG)
// 14..15  : Isolated pawn (MG, EG)
// 16..21  : Passed pawn MG (ranks 2..7)
// 22..27  : Passed pawn EG (ranks 2..7)
// 28..30  : King safety MG (shield, open file, semi-open file)
// 31      : Tempo bonus (side to move)
// 32..415 : MG PSTs (6 piece types x 64 squares, visual a8..h1)
// 416..799: EG PSTs (6 piece types x 64 squares, visual a8..h1)
constexpr int TEXEL_NUM_FEATURES = 800;

struct EntropyOptions {
    bool enabled = false;
    double lambda = 2.0;    // Centipawns per H_fast unit
    double scale = 350.0;   // s in tanh(E_HCE / s)
    double alpha_m = 1.0;   // Weight on log2(M_opp + 1)
    double alpha_t = 1.5;   // Weight on mutual-attack tension T_tension
};

struct EntropyMetrics {
    int opp_mobility = 0;   // M_opp: opponent pseudo-legal mobility count
    int tension_pairs = 0;  // T_tension: mutually attacked piece pairs
    double h_fast = 0.0;    // H_fast = alpha_m * log2(M_opp + 1) + alpha_t * T_tension
};

struct TexelTrace {
    std::array<double, TEXEL_NUM_FEATURES> features{};
    double h_fast = 0.0;
    int opp_mobility = 0;
    int tension_pairs = 0;
    int hce_white_cp = 0;
};

void init();
void set_entropy_options(const EntropyOptions& opts);
const EntropyOptions& entropy_options();

// Export/import flat 800-weight vector (used by Texel tuner & optional runtime loading).
std::array<double, TEXEL_NUM_FEATURES> get_default_weights();
void set_weights(const std::array<double, TEXEL_NUM_FEATURES>& w);
bool load_weights_file(const std::string& path);

// Piece base values (centipawns) — used for MVV-LVA and material display
int piece_value(PieceType pt);

// Computes the fast bitboard entropy proxy for the current position (opponent perspective).
EntropyMetrics compute_entropy(const Board& board);

// Extracts exact phase-weighted feature vector from White's perspective for Texel tuning.
TexelTrace extract_texel_trace(const Board& board);

// Pure classical tapered HCE (zero Smart-Tier math).
int evaluate_hce(const Board& board);

// Full leaf evaluation: E_HCE + lambda_H * tanh(E_HCE / s) * (-H_fast) when entropy is enabled.
int evaluate(const Board& board);

} // namespace eval

} // namespace rohu
