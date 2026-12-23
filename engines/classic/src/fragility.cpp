#include "fragility.hpp"
#include "attacks.hpp"
#include "board.hpp"

#include <algorithm>
#include <iomanip>
#include <sstream>

namespace rohu {
namespace fragility {

namespace {

constexpr int MAX_GRAPH_NODES = 32;

Bitboard piece_attacks(Piece p, Square s, Bitboard occ) {
    Color c = piece_color(p);
    switch (piece_type(p)) {
        case PAWN:   return attacks::pawn_attacks(c, s);
        case KNIGHT: return attacks::knight_attacks(s);
        case BISHOP: return attacks::bishop_attacks(s, occ);
        case ROOK:   return attacks::rook_attacks(s, occ);
        case QUEEN:  return attacks::queen_attacks(s, occ);
        case KING:   return attacks::king_attacks(s);
        default:     return 0;
    }
}

void update_pivot(PivotInfo& best, Square sq, Piece piece, double g, bool attacked) {
    // Prefer attacked pivots weighted by centrality; fall back to highest centrality if none attacked.
    bool better = false;
    if (best.sq == SQ_NONE) {
        better = true;
    } else if (attacked && !best.attacked) {
        better = true;
    } else if (attacked == best.attacked && g > best.centrality) {
        better = true;
    }
    if (better) {
        best.sq = sq;
        best.piece = piece;
        best.centrality = g;
        best.attacked = attacked;
    }
}

} // namespace

FragilityReport analyze(const Board& board, Color perspective, GraphCache* snapshot,
                        const GraphCache* parent, bool tactical) {
    FragilityReport report;

    Square node_sq[MAX_GRAPH_NODES];
    Piece node_piece[MAX_GRAPH_NODES];
    int sq_to_node[SQUARE_NB];
    for (int i = 0; i < SQUARE_NB; ++i) sq_to_node[i] = -1;

    int n = 0;
    Bitboard occ = board.occupancy_all();
    Bitboard scan = occ;
    while (scan && n < MAX_GRAPH_NODES) {
        Square s = pop_lsb(scan);
        node_sq[n] = s;
        node_piece[n] = board.piece_on(s);
        sq_to_node[s] = n;
        ++n;
    }
    report.node_count = n;
    if (snapshot) snapshot->occupied = occ;
    if (n < 3) return report;

    // Adjacency lists (directed attack/defense edges: u -> v)
    int adj[MAX_GRAPH_NODES][MAX_GRAPH_NODES];
    int deg[MAX_GRAPH_NODES]{};
    bool attacked[MAX_GRAPH_NODES]{};
    int edges = 0;
    Bitboard changed_rows = parent ? (parent->occupied ^ occ) : 0;
    Bitboard defenders[MAX_GRAPH_NODES]{};
    int dependencies[MAX_GRAPH_NODES]{};

    for (int u = 0; u < n; ++u) {
        Square sq = node_sq[u];
        // A slider can only change if a blocker changed on its old rays.
        bool unchanged = parent && (parent->occupied & square_bb(sq)) &&
                         parent->piece[sq] == node_piece[u] &&
                         !(parent->attacks[sq] & (occ ^ parent->occupied));
        Bitboard mask = unchanged ? parent->attacks[sq] : piece_attacks(node_piece[u], sq, occ);
        Bitboard atk = mask & occ;
        if (parent && atk != (parent->attacks[sq] & parent->occupied))
            changed_rows |= square_bb(sq);
        if (snapshot) {
            snapshot->piece[sq] = node_piece[u];
            snapshot->attacks[sq] = mask;
        }
        Color u_col = piece_color(node_piece[u]);
        while (atk) {
            Square target = pop_lsb(atk);
            int v = sq_to_node[target];
            if (v >= 0 && v != u) {
                adj[u][deg[u]++] = v;
                ++edges;
                if (piece_color(node_piece[v]) != u_col) {
                    attacked[v] = true;
                } else if (tactical) {
                    defenders[v] |= square_bb(sq);
                }
            }
        }
    }
    report.edge_count = edges;
    if (tactical) {
        for (int v = 0; v < n; ++v) {
            if (!attacked[v] || piece_type(node_piece[v]) == KING) continue;
            int sign = piece_color(node_piece[v]) == perspective ? -1 : 1;
            if (!defenders[v]) report.tactical += sign * 4;
            else if (popcount(defenders[v]) == 1) {
                report.tactical += sign;
                ++dependencies[sq_to_node[lsb(defenders[v])]];
            }
        }
    }

    // Brandes' algorithm for exact unweighted directed betweenness centrality
    double bc[MAX_GRAPH_NODES]{};

    int queue[MAX_GRAPH_NODES];
    int stack[MAX_GRAPH_NODES];
    int dist[MAX_GRAPH_NODES];
    double sigma[MAX_GRAPH_NODES];
    double delta[MAX_GRAPH_NODES];
    int pred[MAX_GRAPH_NODES][MAX_GRAPH_NODES];
    int pred_count[MAX_GRAPH_NODES];

    for (int s = 0; s < n; ++s) {
        Square src = node_sq[s];
        // A shortest path from src cannot change unless a previously
        // reachable vertex has a different outgoing row.
        if (parent && !snapshot && (parent->occupied & square_bb(src)) &&
            parent->reachable[src] && !(parent->reachable[src] & changed_rows)) {
            Bitboard reachable = parent->reachable[src];
            while (reachable) {
                Square dst = pop_lsb(reachable);
                bc[sq_to_node[dst]] += parent->contribution[src][dst];
            }
            ++report.reused_sources;
            continue;
        }
        if (snapshot) snapshot->reachable[src] = 0;
        for (int i = 0; i < n; ++i) {
            dist[i] = -1;
            sigma[i] = 0.0;
            delta[i] = 0.0;
            pred_count[i] = 0;
        }

        dist[s] = 0;
        sigma[s] = 1.0;

        int q_head = 0, q_tail = 0, s_top = 0;
        queue[q_tail++] = s;

        while (q_head < q_tail) {
            int v = queue[q_head++];
            stack[s_top++] = v;

            int dv = dist[v];
            double sv = sigma[v];
            int d_count = deg[v];
            for (int e = 0; e < d_count; ++e) {
                int w = adj[v][e];
                if (dist[w] < 0) {
                    dist[w] = dv + 1;
                    queue[q_tail++] = w;
                }
                if (dist[w] == dv + 1) {
                    sigma[w] += sv;
                    pred[w][pred_count[w]++] = v;
                }
            }
        }

        // Back-propagation of dependencies
        while (s_top > 0) {
            int w = stack[--s_top];
            double sw = sigma[w];
            if (sw > 0.0) {
                double coeff = (1.0 + delta[w]) / sw;
                int pc = pred_count[w];
                for (int i = 0; i < pc; ++i) {
                    int v = pred[w][i];
                    delta[v] += sigma[v] * coeff;
                }
            }
            if (snapshot) {
                snapshot->reachable[src] |= square_bb(node_sq[w]);
                snapshot->contribution[src][node_sq[w]] = w == s ? 0.0 : delta[w];
            }
            if (w != s) {
                bc[w] += delta[w];
            }
        }
    }

    // Normalization for directed graph: 1 / ((n - 1) * (n - 2))
    double norm = 1.0 / static_cast<double>((n - 1) * (n - 2));
    for (int i = 0; i < n; ++i) {
        double g = bc[i] * norm;
        Color c = piece_color(node_piece[i]);
        bool is_atk = attacked[i];
        if (tactical && dependencies[i]) {
            int overload = 4 * (dependencies[i] - 1);
            int vulnerable = is_atk ? 2 + std::min(4, int(g * 40)) : 0;
            report.tactical += (c == perspective ? -1 : 1) * (overload + vulnerable);
        }

        if (c == perspective) {
            if (is_atk) report.f_us += g;
            update_pivot(report.pivot_us, node_sq[i], node_piece[i], g, is_atk);
        } else {
            if (is_atk) report.f_them += g;
            update_pivot(report.pivot_them, node_sq[i], node_piece[i], g, is_atk);
        }
    }

    report.total = report.f_us + report.f_them;
    report.delta = report.f_them - report.f_us;
    return report;
}

std::string format_detailed(const Board& /*board*/, const FragilityReport& report) {
    std::ostringstream oss;
    oss << std::fixed << std::setprecision(4);
    oss << "Directed Interaction Graph: |V|=" << report.node_count
        << " |E|=" << report.edge_count << "\n"
        << "  F_total = " << report.total
        << "  (F_us=" << report.f_us
        << ", F_them=" << report.f_them
        << ", dF=" << (report.delta >= 0.0 ? "+" : "") << report.delta << ")\n";
    if (report.pivot_them.sq != SQ_NONE) {
        oss << "  Enemy pivot: " << piece_to_char(report.pivot_them.piece)
            << "@" << square_to_string(report.pivot_them.sq)
            << " g=" << report.pivot_them.centrality
            << (report.pivot_them.attacked ? " [ATTACKED]" : " [safe]") << "\n";
    }
    if (report.pivot_us.sq != SQ_NONE) {
        oss << "  Own pivot:   " << piece_to_char(report.pivot_us.piece)
            << "@" << square_to_string(report.pivot_us.sq)
            << " g=" << report.pivot_us.centrality
            << (report.pivot_us.attacked ? " [ATTACKED]" : " [safe]") << "\n";
    }
    return oss.str();
}

} // namespace fragility
} // namespace rohu
