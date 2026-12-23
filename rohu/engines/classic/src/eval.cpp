#include "eval.hpp"
#include "attacks.hpp"
#include "board.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>

namespace rohu {
namespace eval {

namespace {

EntropyOptions g_entropy_opts;
double g_log2_table[256];
bool g_eval_inited = false;

Bitboard piece_attack_mask(Piece p, Square s, Bitboard occ) {
    switch (piece_type(p)) {
        case PAWN:   return attacks::pawn_attacks(piece_color(p), s);
        case KNIGHT: return attacks::knight_attacks(s);
        case BISHOP: return attacks::bishop_attacks(s, occ);
        case ROOK:   return attacks::rook_attacks(s, occ);
        case QUEEN:  return attacks::queen_attacks(s, occ);
        case KING:   return attacks::king_attacks(s);
        default:     return 0;
    }
}

// Fast bounded rational approximation of tanh(x), max error < 0.005, zero libm call.
inline double fast_tanh(double x) {
    if (x >= 3.0) return 1.0;
    if (x <= -3.0) return -1.0;
    double x2 = x * x;
    return x * (27.0 + x2) / (27.0 + 9.0 * x2);
}

// Single-pass computation of opponent pseudo-legal mobility and exact mutual attack pairs.
// Reuses every sliding-piece magic lookup once instead of twice.
EntropyMetrics compute_entropy_single_pass(const Board& board, Color opp) {
    EntropyMetrics out;
    Bitboard occ = board.occupancy_all();
    Bitboard empty = ~occ;
    Bitboard w_occ = board.occupancy(WHITE);
    Bitboard b_occ = board.occupancy(BLACK);

    Bitboard w_atk_b = 0;
    Bitboard b_atk_w = 0;
    int opp_mob = 0;

    // White pawns
    {
        Bitboard wp = board.pieces_bb(WHITE, PAWN);
        Bitboard cap_l = (wp << 7) & ~FILE_H_BB;
        Bitboard cap_r = (wp << 9) & ~FILE_A_BB;
        w_atk_b |= (cap_l | cap_r) & b_occ;
        if (opp == WHITE) {
            Bitboard single = (wp << 8) & empty;
            opp_mob += popcount(single)
                     + popcount(((single & RANK_3_BB) << 8) & empty)
                     + popcount(cap_l & b_occ)
                     + popcount(cap_r & b_occ);
        }
    }
    // Black pawns
    {
        Bitboard bp = board.pieces_bb(BLACK, PAWN);
        Bitboard cap_l = (bp >> 9) & ~FILE_H_BB;
        Bitboard cap_r = (bp >> 7) & ~FILE_A_BB;
        b_atk_w |= (cap_l | cap_r) & w_occ;
        if (opp == BLACK) {
            Bitboard single = (bp >> 8) & empty;
            opp_mob += popcount(single)
                     + popcount(((single & RANK_6_BB) >> 8) & empty)
                     + popcount(cap_l & w_occ)
                     + popcount(cap_r & w_occ);
        }
    }

    // Helper lambda for non-pawn pieces (one magic lookup per piece)
    auto scan_side = [&](Color c, Bitboard enemy_occ, Bitboard& atk_enemy) {
        Bitboard non_friendly = ~board.occupancy(c);
        bool count_mob = (c == opp);
        Bitboard b = board.pieces_bb(c, KNIGHT);
        while (b) {
            Bitboard atk = attacks::knight_attacks(pop_lsb(b));
            atk_enemy |= atk & enemy_occ;
            if (count_mob) opp_mob += popcount(atk & non_friendly);
        }
        b = board.pieces_bb(c, BISHOP);
        while (b) {
            Bitboard atk = attacks::bishop_attacks(pop_lsb(b), occ);
            atk_enemy |= atk & enemy_occ;
            if (count_mob) opp_mob += popcount(atk & non_friendly);
        }
        b = board.pieces_bb(c, ROOK);
        while (b) {
            Bitboard atk = attacks::rook_attacks(pop_lsb(b), occ);
            atk_enemy |= atk & enemy_occ;
            if (count_mob) opp_mob += popcount(atk & non_friendly);
        }
        b = board.pieces_bb(c, QUEEN);
        while (b) {
            Bitboard atk = attacks::queen_attacks(pop_lsb(b), occ);
            atk_enemy |= atk & enemy_occ;
            if (count_mob) opp_mob += popcount(atk & non_friendly);
        }
        Square ksq = board.king_square(c);
        if (ksq != SQ_NONE) {
            Bitboard atk = attacks::king_attacks(ksq);
            atk_enemy |= atk & enemy_occ;
            if (count_mob) opp_mob += popcount(atk & non_friendly);
        }
    };

    scan_side(WHITE, b_occ, w_atk_b);
    scan_side(BLACK, w_occ, b_atk_w);

    int pairs = 0;
    if (w_atk_b && b_atk_w) {
        Bitboard w_candidates = b_atk_w;
        while (w_candidates) {
            Square wsq = pop_lsb(w_candidates);
            Bitboard w_hits = piece_attack_mask(board.piece_on(wsq), wsq, occ) & w_atk_b;
            while (w_hits) {
                Square bsq = pop_lsb(w_hits);
                if (piece_attack_mask(board.piece_on(bsq), bsq, occ) & square_bb(wsq)) {
                    ++pairs;
                }
            }
        }
    }

    out.opp_mobility = opp_mob;
    out.tension_pairs = pairs;
    int idx = std::min(opp_mob, 255);
    out.h_fast = g_entropy_opts.alpha_m * g_log2_table[idx]
               + g_entropy_opts.alpha_t * static_cast<double>(pairs);
    return out;
}

// Tapered game phase weights (total starting phase = 24)
constexpr int PHASE_INC[PIECE_TYPE_NB] = { 0, 0, 1, 1, 2, 4, 0 };
constexpr int MAX_PHASE = 24;

// Middlegame & Endgame base piece values (centipawns)
constexpr int MG_VALUE[PIECE_TYPE_NB] = { 0,  82, 337, 365, 477, 1025, 0 };
constexpr int EG_VALUE[PIECE_TYPE_NB] = { 0,  94, 281, 297, 512,  936, 0 };

// Flip rank vertically so tables are written naturally from White's point of view (a8..h1)
constexpr int flip_sq(int sq) {
    return sq ^ 56;
}

// Classical tapered Piece-Square Tables (PeSTO-inspired), indexed by visual rank (a8..h1)
constexpr int MG_PAWN_PST[64] = {
      0,   0,   0,   0,   0,   0,   0,   0,
     98, 134,  61,  95,  68, 126,  34, -11,
     -6,   7,  26,  31,  65,  56,  25, -20,
    -14,  13,   6,  21,  23,  12,  17, -23,
    -27,  -2,  -5,  12,  17,   6,  10, -25,
    -26,  -4,  -4, -10,   3,   3,  33, -12,
    -35,  -1, -20, -23, -15,  24,  38, -22,
      0,   0,   0,   0,   0,   0,   0,   0
};

constexpr int EG_PAWN_PST[64] = {
      0,   0,   0,   0,   0,   0,   0,   0,
    178, 173, 158, 134, 147, 132, 165, 187,
     94, 100,  85,  67,  56,  53,  82,  84,
     32,  24,  13,   5,  -2,   4,  17,  17,
     13,   9,  -3,  -7,  -7,  -8,   3,  -1,
      4,   7,  -6,   1,   0,  -5,  -1,  -8,
     13,   8,   8,  10,  13,   0,   2,  -7,
      0,   0,   0,   0,   0,   0,   0,   0
};

constexpr int MG_KNIGHT_PST[64] = {
   -167, -89, -34, -49,  61, -97, -15, -107,
    -73, -41,  72,  36,  23,  62,   7,  -17,
    -47,  60,  37,  65,  84, 129,  73,   44,
     -9,  17,  19,  53,  37,  69,  18,   22,
    -13,   4,  16,  13,  28,  19,  21,   -8,
    -23,  -9,  12,  10,  19,  17,  25,  -16,
    -29, -53, -12,  -3,  -1,  18, -14,  -19,
   -105, -21, -58, -33, -17, -28, -19,  -23
};

constexpr int EG_KNIGHT_PST[64] = {
    -58, -38, -13, -28, -31, -27, -63, -99,
    -25,  -8, -25,  -2,  -9, -25, -24, -52,
    -24, -20,  10,   9,  -1,  -9, -19, -41,
    -17,   3,  22,  22,  22,  11,   8, -18,
    -18,  -6,  16,  25,  16,  17,   4, -18,
    -23,  -3,  -1,  15,  10,  -3, -20, -22,
    -42, -20, -10,  -5,  -2, -20, -23, -44,
    -29, -51, -23, -15, -22, -18, -50, -64
};

constexpr int MG_BISHOP_PST[64] = {
    -29,   4, -82, -37, -25, -42,   7,  -8,
    -26,  16, -18, -13,  30,  59,  18, -47,
    -16,  37,  43,  40,  35,  50,  37,  -2,
     -4,   5,  19,  50,  37,  37,   7,  -2,
     -6,  13,  13,  26,  34,  12,  10,   4,
      0,  15,  15,  15,  14,  27,  18,  10,
      4,  15,  16,   0,   7,  21,  33,   1,
    -33,  -3, -14, -21, -13, -12, -39, -21
};

constexpr int EG_BISHOP_PST[64] = {
    -14, -21, -11,  -8,  -7,  -9, -17, -24,
     -8,  -4,   7, -12,  -3, -13,  -4, -14,
      2,  -8,   0,  -1,  -2,   6,   0,   4,
     -3,   9,  12,   9,  14,  10,   3,   2,
     -6,   3,  13,  19,   7,  10,  -3,  -9,
    -12,  -3,   8,  10,  13,   3,  -7, -15,
    -14, -18,  -7,  -1,   4,  -9, -15, -27,
    -23,  -9, -23,  -5,  -9, -16,  -5, -17
};

constexpr int MG_ROOK_PST[64] = {
     32,  42,  32,  51,  63,   9,  31,  43,
     27,  32,  58,  62,  80,  67,  26,  44,
     -5,  19,  26,  36,  17,  45,  61,  16,
    -24, -11,   7,  26,  24,  35,  -8, -20,
    -36, -26, -12,  -1,   9,  -7,   6, -23,
    -45, -25, -16, -17,   3,   0,  -5, -33,
    -44, -16, -20,  -9,  -1,  11,  -6, -71,
    -19, -13,   1,  17,  16,   7, -37, -26
};

constexpr int EG_ROOK_PST[64] = {
     13,  10,  18,  15,  12,  12,   8,   5,
     11,  13,  13,  11,  -3,   3,   8,   3,
      7,   7,   7,   5,   4,  -3,  -5,  -3,
      4,   3,  13,   1,   2,   1,  -1,   2,
      3,   5,   8,   4,  -5,  -6,  -8, -11,
     -4,   0,  -5,  -1,  -7, -12,  -8, -16,
     -6,  -6,   0,   2,  -9,  -9, -11,  -3,
     -9,   2,   3,  -1,  -5, -13,   4, -20
};

constexpr int MG_QUEEN_PST[64] = {
    -28,   0,  29,  12,  59,  44,  43,  45,
    -24, -39,  -5,   1, -16,  57,  28,  54,
    -13, -17,   7,   8,  29,  56,  47,  57,
    -27, -27, -16, -16,  -1,  17,  -2,   1,
     -9, -26,  -9, -10,  -2,  -4,   3,  -3,
    -14,   2, -11,  -2,  -5,   2,  14,   5,
    -35,  -8,  11,   2,   8,  15,  -3,   1,
     -1, -18,  -9,  10, -15, -25, -31, -50
};

constexpr int EG_QUEEN_PST[64] = {
     -9,  22,  22,  27,  27,  19,  10,  20,
    -17,  20,  32,  41,  58,  25,  30,   0,
    -20,   6,   9,  49,  47,  35,  19,   9,
      3,  22,  24,  45,  57,  40,  57,  36,
    -18,  28,  19,  47,  31,  34,  39,  23,
    -16, -27,  15,   6,   9,  17,  10,   5,
    -22, -23, -30, -16, -16, -23, -36, -32,
    -33, -28, -22, -43,  -5, -32, -20, -41
};

constexpr int MG_KING_PST[64] = {
    -65,  23,  16, -15, -56, -34,   2,  13,
     29,  -1, -20,  -7,  -8,  -4, -38, -29,
     -9,  24,   2, -16, -20,   6,  22, -22,
    -17, -20, -12, -27, -30, -25, -14, -36,
    -49,  -1, -27, -39, -46, -44, -33, -51,
    -14, -14, -22, -46, -44, -30, -15, -27,
      1,   7,  -8, -64, -43, -16,   9,   8,
    -15,  36,  12, -54,   8, -28,  24,  14
};

constexpr int EG_KING_PST[64] = {
    -74, -35, -18, -18, -11,  15,   4, -17,
    -12,  17,  14,  17,  17,  38,  23,  11,
     10,  17,  23,  15,  20,  45,  44,  13,
     -8,  22,  24,  27,  26,  33,  26,   3,
    -18,  -4,  21,  24,  27,  23,   9, -11,
    -19,  -3,  11,  21,  23,  16,   7,  -9,
    -27, -11,   4,  13,  14,   4,  -5, -17,
    -53, -34, -21, -11, -28, -14, -24, -43
};

const int* const MG_PST[PIECE_TYPE_NB] = {
    nullptr, MG_PAWN_PST, MG_KNIGHT_PST, MG_BISHOP_PST, MG_ROOK_PST, MG_QUEEN_PST, MG_KING_PST
};
const int* const EG_PST[PIECE_TYPE_NB] = {
    nullptr, EG_PAWN_PST, EG_KNIGHT_PST, EG_BISHOP_PST, EG_ROOK_PST, EG_QUEEN_PST, EG_KING_PST
};

// Classical positional bonuses/penalties (centipawns)
constexpr int BISHOP_PAIR_MG = 30;
constexpr int BISHOP_PAIR_EG = 45;

constexpr int DOUBLED_PAWN_MG = -12;
constexpr int DOUBLED_PAWN_EG = -18;

constexpr int ISOLATED_PAWN_MG = -15;
constexpr int ISOLATED_PAWN_EG = -20;

constexpr int PASSED_PAWN_MG[8] = { 0,  5, 10, 20, 35, 60, 100, 0 };
constexpr int PASSED_PAWN_EG[8] = { 0, 10, 20, 38, 65, 110, 175, 0 };

constexpr int KING_SHIELD_BONUS = 10;
constexpr int KING_OPEN_FILE_PENALTY = -24;
constexpr int KING_SEMI_OPEN_FILE_PENALTY = -12;

// Active mutable evaluation weights (initialized from classical PeSTO defaults)
int g_mg_value[PIECE_TYPE_NB] = { 0,  82, 337, 365, 477, 1025, 0 };
int g_eg_value[PIECE_TYPE_NB] = { 0,  94, 281, 297, 512,  936, 0 };
int g_mg_pst[PIECE_TYPE_NB][64];
int g_eg_pst[PIECE_TYPE_NB][64];
int g_bishop_pair_mg = BISHOP_PAIR_MG;
int g_bishop_pair_eg = BISHOP_PAIR_EG;
int g_doubled_mg = DOUBLED_PAWN_MG;
int g_doubled_eg = DOUBLED_PAWN_EG;
int g_isolated_mg = ISOLATED_PAWN_MG;
int g_isolated_eg = ISOLATED_PAWN_EG;
int g_passed_mg[8] = { 0,  5, 10, 20, 35, 60, 100, 0 };
int g_passed_eg[8] = { 0, 10, 20, 38, 65, 110, 175, 0 };
int g_king_shield = KING_SHIELD_BONUS;
int g_king_open = KING_OPEN_FILE_PENALTY;
int g_king_semi_open = KING_SEMI_OPEN_FILE_PENALTY;
int g_tempo = 10;

void load_default_active_weights() {
    for (int pt = 0; pt < PIECE_TYPE_NB; ++pt) {
        g_mg_value[pt] = MG_VALUE[pt];
        g_eg_value[pt] = EG_VALUE[pt];
        g_passed_mg[pt < 8 ? pt : 0] = PASSED_PAWN_MG[pt < 8 ? pt : 0];
        g_passed_eg[pt < 8 ? pt : 0] = PASSED_PAWN_EG[pt < 8 ? pt : 0];
        for (int sq = 0; sq < 64; ++sq) {
            g_mg_pst[pt][sq] = MG_PST[pt] ? MG_PST[pt][sq] : 0;
            g_eg_pst[pt][sq] = EG_PST[pt] ? EG_PST[pt][sq] : 0;
        }
    }
    g_passed_mg[7] = PASSED_PAWN_MG[7];
    g_passed_eg[7] = PASSED_PAWN_EG[7];
    g_bishop_pair_mg = BISHOP_PAIR_MG;
    g_bishop_pair_eg = BISHOP_PAIR_EG;
    g_doubled_mg = DOUBLED_PAWN_MG;
    g_doubled_eg = DOUBLED_PAWN_EG;
    g_isolated_mg = ISOLATED_PAWN_MG;
    g_isolated_eg = ISOLATED_PAWN_EG;
    g_king_shield = KING_SHIELD_BONUS;
    g_king_open = KING_OPEN_FILE_PENALTY;
    g_king_semi_open = KING_SEMI_OPEN_FILE_PENALTY;
    g_tempo = 10;
}

constexpr Bitboard FILE_MASKS[8] = {
    FILE_A_BB, FILE_B_BB, FILE_C_BB, FILE_D_BB,
    FILE_E_BB, FILE_F_BB, FILE_G_BB, FILE_H_BB
};

constexpr Bitboard ADJACENT_FILE_MASKS[8] = {
    FILE_B_BB,
    FILE_A_BB | FILE_C_BB,
    FILE_B_BB | FILE_D_BB,
    FILE_C_BB | FILE_E_BB,
    FILE_D_BB | FILE_F_BB,
    FILE_E_BB | FILE_G_BB,
    FILE_F_BB | FILE_H_BB,
    FILE_G_BB
};

Bitboard passed_pawn_mask(Color c, Square s) {
    int f = file_of(s);
    int r = rank_of(s);
    Bitboard files = FILE_MASKS[f] | ADJACENT_FILE_MASKS[f];
    Bitboard ahead = 0;
    if (c == WHITE) {
        if (r < 7) ahead = ~((Bitboard(1) << ((r + 1) * 8)) - 1);
    } else {
        if (r > 0) ahead = (Bitboard(1) << (r * 8)) - 1;
    }
    return files & ahead;
}

void eval_pawn_structure(Color c, Bitboard my_pawns, Bitboard opp_pawns, int& mg, int& eg) {
    int sign = (c == WHITE) ? 1 : -1;

    // Doubled pawns per file
    for (int f = 0; f < 8; ++f) {
        int count = popcount(my_pawns & FILE_MASKS[f]);
        if (count > 1) {
            mg += sign * g_doubled_mg * (count - 1);
            eg += sign * g_doubled_eg * (count - 1);
        }
    }

    // Isolated and passed pawns
    Bitboard p = my_pawns;
    while (p) {
        Square s = pop_lsb(p);
        int f = file_of(s);
        int rel_rank = (c == WHITE) ? rank_of(s) : (7 - rank_of(s));

        if ((my_pawns & ADJACENT_FILE_MASKS[f]) == 0) {
            mg += sign * g_isolated_mg;
            eg += sign * g_isolated_eg;
        }

        if ((opp_pawns & passed_pawn_mask(c, s)) == 0) {
            mg += sign * g_passed_mg[rel_rank];
            eg += sign * g_passed_eg[rel_rank];
        }
    }
}

int eval_king_safety_mg(Color c, Square ksq, Bitboard my_pawns, Bitboard opp_pawns) {
    if (ksq == SQ_NONE) return 0;
    int score = 0;
    int kf = file_of(ksq);
    int kr = rank_of(ksq);
    int dir = (c == WHITE) ? 1 : -1;

    // Check king file and adjacent files
    for (int df = -1; df <= 1; ++df) {
        int f = kf + df;
        if (f < 0 || f > 7) continue;

        bool has_my_pawn = (my_pawns & FILE_MASKS[f]) != 0;
        bool has_opp_pawn = (opp_pawns & FILE_MASKS[f]) != 0;

        if (!has_my_pawn && !has_opp_pawn) {
            score += g_king_open;
        } else if (!has_my_pawn) {
            score += g_king_semi_open;
        }

        // Direct pawn shield 1 or 2 ranks in front of the king
        int r1 = kr + dir;
        if (r1 >= 0 && r1 <= 7 && (my_pawns & square_bb(make_square(f, r1)))) {
            score += g_king_shield;
        } else {
            int r2 = kr + 2 * dir;
            if (r2 >= 0 && r2 <= 7 && (my_pawns & square_bb(make_square(f, r2)))) {
                score += g_king_shield / 2;
            }
        }
    }

    return score;
}

} // namespace

void init() {
    if (g_eval_inited) return;
    load_default_active_weights();
    for (int i = 0; i < 256; ++i) {
        g_log2_table[i] = std::log2(static_cast<double>(i + 1));
    }
    g_eval_inited = true;
}

std::array<double, TEXEL_NUM_FEATURES> get_default_weights() {
    std::array<double, TEXEL_NUM_FEATURES> w{};
    for (int i = 0; i < 5; ++i) {
        w[i] = MG_VALUE[i + 1];
        w[5 + i] = EG_VALUE[i + 1];
    }
    w[10] = BISHOP_PAIR_MG;
    w[11] = BISHOP_PAIR_EG;
    w[12] = DOUBLED_PAWN_MG;
    w[13] = DOUBLED_PAWN_EG;
    w[14] = ISOLATED_PAWN_MG;
    w[15] = ISOLATED_PAWN_EG;
    for (int r = 1; r <= 6; ++r) {
        w[16 + (r - 1)] = PASSED_PAWN_MG[r];
        w[22 + (r - 1)] = PASSED_PAWN_EG[r];
    }
    w[28] = KING_SHIELD_BONUS;
    w[29] = KING_OPEN_FILE_PENALTY;
    w[30] = KING_SEMI_OPEN_FILE_PENALTY;
    w[31] = 10.0;
    for (int pt = 1; pt <= 6; ++pt) {
        for (int sq = 0; sq < 64; ++sq) {
            w[32 + (pt - 1) * 64 + sq] = MG_PST[pt][sq];
            w[416 + (pt - 1) * 64 + sq] = EG_PST[pt][sq];
        }
    }
    return w;
}

void set_weights(const std::array<double, TEXEL_NUM_FEATURES>& w) {
    if (!g_eval_inited) init();
    for (int i = 0; i < 5; ++i) {
        g_mg_value[i + 1] = static_cast<int>(std::lround(w[i]));
        g_eg_value[i + 1] = static_cast<int>(std::lround(w[5 + i]));
    }
    g_bishop_pair_mg = static_cast<int>(std::lround(w[10]));
    g_bishop_pair_eg = static_cast<int>(std::lround(w[11]));
    g_doubled_mg = static_cast<int>(std::lround(w[12]));
    g_doubled_eg = static_cast<int>(std::lround(w[13]));
    g_isolated_mg = static_cast<int>(std::lround(w[14]));
    g_isolated_eg = static_cast<int>(std::lround(w[15]));
    for (int r = 1; r <= 6; ++r) {
        g_passed_mg[r] = static_cast<int>(std::lround(w[16 + (r - 1)]));
        g_passed_eg[r] = static_cast<int>(std::lround(w[22 + (r - 1)]));
    }
    g_king_shield = static_cast<int>(std::lround(w[28]));
    g_king_open = static_cast<int>(std::lround(w[29]));
    g_king_semi_open = static_cast<int>(std::lround(w[30]));
    g_tempo = static_cast<int>(std::lround(w[31]));
    for (int pt = 1; pt <= 6; ++pt) {
        for (int sq = 0; sq < 64; ++sq) {
            g_mg_pst[pt][sq] = static_cast<int>(std::lround(w[32 + (pt - 1) * 64 + sq]));
            g_eg_pst[pt][sq] = static_cast<int>(std::lround(w[416 + (pt - 1) * 64 + sq]));
        }
    }
}

bool load_weights_file(const std::string& path) {
    std::ifstream in(path);
    if (!in) return false;
    std::array<double, TEXEL_NUM_FEATURES> w{};
    for (int i = 0; i < TEXEL_NUM_FEATURES; ++i) {
        if (!(in >> w[i])) return false;
    }
    set_weights(w);
    return true;
}

void set_entropy_options(const EntropyOptions& opts) {
    g_entropy_opts = opts;
}

const EntropyOptions& entropy_options() {
    return g_entropy_opts;
}

int piece_value(PieceType pt) {
    static constexpr int VAL[PIECE_TYPE_NB] = { 0, 100, 320, 330, 500, 900, 20000 };
    return VAL[pt];
}

EntropyMetrics compute_entropy(const Board& board) {
    if (!g_eval_inited) init();
    return compute_entropy_single_pass(board, ~board.side_to_move());
}

TexelTrace extract_texel_trace(const Board& board) {
    if (!g_eval_inited) init();
    TexelTrace trace;

    int phase = 0;
    for (int idx = 0; idx < 12; ++idx) {
        Piece p = bb_index_to_piece(idx);
        phase += popcount(board.pieces_bb(p)) * PHASE_INC[piece_type(p)];
    }
    double mg_w = static_cast<double>(std::min(phase, MAX_PHASE)) / static_cast<double>(MAX_PHASE);
    double eg_w = 1.0 - mg_w;

    for (int idx = 0; idx < 12; ++idx) {
        Piece p = bb_index_to_piece(idx);
        Color c = piece_color(p);
        PieceType pt = piece_type(p);
        double sign = (c == WHITE) ? 1.0 : -1.0;

        Bitboard b = board.pieces_bb(p);
        while (b) {
            Square s = pop_lsb(b);
            int pst_sq = (c == WHITE) ? flip_sq(static_cast<int>(s)) : static_cast<int>(s);
            if (pt != KING) {
                trace.features[static_cast<std::size_t>(pt - 1)] += sign * mg_w;
                trace.features[static_cast<std::size_t>(5 + pt - 1)] += sign * eg_w;
            }
            trace.features[static_cast<std::size_t>(32 + (pt - 1) * 64 + pst_sq)] += sign * mg_w;
            trace.features[static_cast<std::size_t>(416 + (pt - 1) * 64 + pst_sq)] += sign * eg_w;
        }
    }

    if (popcount(board.pieces_bb(WHITE, BISHOP)) >= 2) {
        trace.features[10] += mg_w;
        trace.features[11] += eg_w;
    }
    if (popcount(board.pieces_bb(BLACK, BISHOP)) >= 2) {
        trace.features[10] -= mg_w;
        trace.features[11] -= eg_w;
    }

    Bitboard w_pawns = board.pieces_bb(WHITE, PAWN);
    Bitboard b_pawns = board.pieces_bb(BLACK, PAWN);
    auto add_pawns = [&](Color c, Bitboard my_pawns, Bitboard opp_pawns) {
        double sign = (c == WHITE) ? 1.0 : -1.0;
        for (int f = 0; f < 8; ++f) {
            int count = popcount(my_pawns & FILE_MASKS[f]);
            if (count > 1) {
                trace.features[12] += sign * (count - 1) * mg_w;
                trace.features[13] += sign * (count - 1) * eg_w;
            }
        }
        Bitboard p = my_pawns;
        while (p) {
            Square s = pop_lsb(p);
            int f = file_of(s);
            int rel_rank = (c == WHITE) ? rank_of(s) : (7 - rank_of(s));
            if ((my_pawns & ADJACENT_FILE_MASKS[f]) == 0) {
                trace.features[14] += sign * mg_w;
                trace.features[15] += sign * eg_w;
            }
            if ((opp_pawns & passed_pawn_mask(c, s)) == 0 && rel_rank >= 1 && rel_rank <= 6) {
                trace.features[static_cast<std::size_t>(16 + rel_rank - 1)] += sign * mg_w;
                trace.features[static_cast<std::size_t>(22 + rel_rank - 1)] += sign * eg_w;
            }
        }
    };
    add_pawns(WHITE, w_pawns, b_pawns);
    add_pawns(BLACK, b_pawns, w_pawns);

    auto add_king = [&](Color c, Square ksq, Bitboard my_pawns, Bitboard opp_pawns) {
        if (ksq == SQ_NONE) return;
        double sign = (c == WHITE) ? 1.0 : -1.0;
        int kf = file_of(ksq);
        int kr = rank_of(ksq);
        int dir = (c == WHITE) ? 1 : -1;
        for (int df = -1; df <= 1; ++df) {
            int f = kf + df;
            if (f < 0 || f > 7) continue;
            bool has_my = (my_pawns & FILE_MASKS[f]) != 0;
            bool has_opp = (opp_pawns & FILE_MASKS[f]) != 0;
            if (!has_my && !has_opp) trace.features[29] += sign * mg_w;
            else if (!has_my) trace.features[30] += sign * mg_w;

            int r1 = kr + dir;
            if (r1 >= 0 && r1 <= 7 && (my_pawns & square_bb(make_square(f, r1)))) {
                trace.features[28] += sign * mg_w;
            } else {
                int r2 = kr + 2 * dir;
                if (r2 >= 0 && r2 <= 7 && (my_pawns & square_bb(make_square(f, r2)))) {
                    trace.features[28] += sign * 0.5 * mg_w;
                }
            }
        }
    };
    add_king(WHITE, board.king_square(WHITE), w_pawns, b_pawns);
    add_king(BLACK, board.king_square(BLACK), b_pawns, w_pawns);

    trace.features[31] = (board.side_to_move() == WHITE) ? 1.0 : -1.0;

    EntropyMetrics ent = compute_entropy(board);
    trace.h_fast = ent.h_fast;
    trace.opp_mobility = ent.opp_mobility;
    trace.tension_pairs = ent.tension_pairs;

    int stm_hce = evaluate_hce(board);
    trace.hce_white_cp = (board.side_to_move() == WHITE) ? stm_hce : -stm_hce;
    return trace;
}

int evaluate_hce(const Board& board) {
    if (!g_eval_inited) init();
    int mg = 0;
    int eg = 0;
    int phase = 0;

    for (int idx = 0; idx < 12; ++idx) {
        Piece p = bb_index_to_piece(idx);
        Color c = piece_color(p);
        PieceType pt = piece_type(p);
        int sign = (c == WHITE) ? 1 : -1;

        Bitboard b = board.pieces_bb(p);
        while (b) {
            Square s = pop_lsb(b);
            int pst_sq = (c == WHITE) ? flip_sq(static_cast<int>(s)) : static_cast<int>(s);
            mg += sign * (g_mg_value[pt] + g_mg_pst[pt][pst_sq]);
            eg += sign * (g_eg_value[pt] + g_eg_pst[pt][pst_sq]);
            phase += PHASE_INC[pt];
        }
    }

    // Bishop pair bonus
    if (popcount(board.pieces_bb(WHITE, BISHOP)) >= 2) {
        mg += g_bishop_pair_mg;
        eg += g_bishop_pair_eg;
    }
    if (popcount(board.pieces_bb(BLACK, BISHOP)) >= 2) {
        mg -= g_bishop_pair_mg;
        eg -= g_bishop_pair_eg;
    }

    // Pawn structure
    Bitboard w_pawns = board.pieces_bb(WHITE, PAWN);
    Bitboard b_pawns = board.pieces_bb(BLACK, PAWN);
    eval_pawn_structure(WHITE, w_pawns, b_pawns, mg, eg);
    eval_pawn_structure(BLACK, b_pawns, w_pawns, mg, eg);

    // King safety (middlegame weighted)
    mg += eval_king_safety_mg(WHITE, board.king_square(WHITE), w_pawns, b_pawns);
    mg -= eval_king_safety_mg(BLACK, board.king_square(BLACK), b_pawns, w_pawns);

    // Tapered interpolation
    int mg_phase = std::min(phase, MAX_PHASE);
    int eg_phase = MAX_PHASE - mg_phase;
    int score = (mg * mg_phase + eg * eg_phase) / MAX_PHASE;

    // Tempo bonus for side to move
    return (board.side_to_move() == WHITE) ? (score + g_tempo) : (-score + g_tempo);
}

int evaluate(const Board& board) {
    int e_hce = evaluate_hce(board);
    if (!g_entropy_opts.enabled || g_entropy_opts.lambda == 0.0 || e_hce == 0) {
        return e_hce;
    }

    EntropyMetrics ent = compute_entropy(board);
    double gate = fast_tanh(static_cast<double>(e_hce) / std::max(1.0, g_entropy_opts.scale));
    double adj = g_entropy_opts.lambda * gate * (-ent.h_fast);
    return e_hce + static_cast<int>(std::lround(adj));
}

} // namespace eval
} // namespace rohu
