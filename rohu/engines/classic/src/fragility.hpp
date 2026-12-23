#pragma once

#include "types.hpp"

#include <string>

namespace rohu {

class Board;

namespace fragility {

struct PivotInfo {
    Square sq = SQ_NONE;
    Piece piece = NO_PIECE;
    double centrality = 0.0;
    bool attacked = false;
};

struct FragilityReport {
    double f_us = 0.0;       // Sum of a(p) * g(p) over perspective's pieces
    double f_them = 0.0;     // Sum of a(p) * g(p) over opponent's pieces
    double total = 0.0;      // F = F_us + F_them
    double delta = 0.0;      // dF = F_them - F_us (positive = opponent more fragile)

    int tactical = 0; // Enemy exposure minus own exposure, in heuristic cp
    int reused_sources = 0;
    int node_count = 0;      // |V| <= 32
    int edge_count = 0;      // |E| directed attack/defense edges

    PivotInfo pivot_them;    // Highest-fragility (or highest-centrality) enemy pivot
    PivotInfo pivot_us;      // Highest-fragility (or highest-centrality) own pivot
};

// Computes the directed piece-interaction graph G=(V,E) and normalized Brandes'
// betweenness centrality g(p_i), split directionally relative to `perspective`.
// Strictly intended for Smart Tier (root & top 1-2 plies).
// Immutable root snapshot for sibling comparisons. Square indexing survives
// captures, promotions and castling without remapping piece identities.
struct GraphCache {
    Bitboard occupied = 0;
    Piece piece[64]{};
    Bitboard attacks[64]{}, reachable[64]{};
    double contribution[64][64]{};
};

FragilityReport analyze(const Board& board, Color perspective,
                        GraphCache* snapshot = nullptr, const GraphCache* parent = nullptr,
                        bool tactical = false);

// Pretty multi-line breakdown for interactive glass-box inspection (`fragility` cmd).
std::string format_detailed(const Board& board, const FragilityReport& report);

} // namespace fragility

} // namespace rohu
