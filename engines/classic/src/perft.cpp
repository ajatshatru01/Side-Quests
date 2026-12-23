#include "perft.hpp"
#include "movegen.hpp"

#include <chrono>
#include <iostream>
#include <vector>

namespace rohu {
namespace perft {

std::uint64_t count(Board& board, int depth) {
    if (depth == 0) return 1ULL;

    MoveList list;
    movegen::generate_pseudo_legal(board, list);

    std::uint64_t nodes = 0;
    for (int i = 0; i < list.count; ++i) {
        Move m = list[i];
        if (!board.make_move(m)) continue;
        nodes += count(board, depth - 1);
        board.unmake_move(m);
    }
    return nodes;
}

void divide(Board& board, int depth) {
    auto start = std::chrono::steady_clock::now();
    MoveList list;
    movegen::generate_pseudo_legal(board, list);

    std::uint64_t total = 0;
    for (int i = 0; i < list.count; ++i) {
        Move m = list[i];
        if (!board.make_move(m)) continue;
        std::uint64_t sub = (depth > 1) ? count(board, depth - 1) : 1ULL;
        board.unmake_move(m);
        total += sub;
        std::cout << m.to_uci() << ": " << sub << "\n";
    }

    auto end = std::chrono::steady_clock::now();
    double secs = std::chrono::duration<double>(end - start).count();
    std::uint64_t nps = secs > 0.0 ? static_cast<std::uint64_t>(total / secs) : 0;
    std::cout << "\nNodes searched: " << total
              << " (" << static_cast<int>(secs * 1000.0) << " ms, "
              << nps << " nps)\n" << std::flush;
}

namespace {

struct PerftCase {
    const char* name;
    const char* fen;
    int depth;
    std::uint64_t expected;
};

const std::vector<PerftCase> kSuite = {
    { "Startpos",   STARTPOS_FEN, 1, 20ULL },
    { "Startpos",   STARTPOS_FEN, 2, 400ULL },
    { "Startpos",   STARTPOS_FEN, 3, 8902ULL },
    { "Startpos",   STARTPOS_FEN, 4, 197281ULL },
    { "Startpos",   STARTPOS_FEN, 5, 4865609ULL },
    { "Kiwipete",   "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 1, 48ULL },
    { "Kiwipete",   "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 2, 2039ULL },
    { "Kiwipete",   "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862ULL },
    { "Kiwipete",   "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4, 4085603ULL },
    { "Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 1, 14ULL },
    { "Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 2, 191ULL },
    { "Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 3, 2812ULL },
    { "Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4, 43238ULL },
    { "Position 3", "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624ULL },
    { "Position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 1, 6ULL },
    { "Position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 2, 264ULL },
    { "Position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 3, 9467ULL },
    { "Position 4", "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333ULL },
    { "Position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 1, 44ULL },
    { "Position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 2, 1486ULL },
    { "Position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3, 62379ULL },
    { "Position 5", "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4, 2103487ULL },
    { "Position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 1, 46ULL },
    { "Position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 2, 2079ULL },
    { "Position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 3, 89890ULL },
    { "Position 6", "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4, 3894594ULL },
};

} // namespace

bool run_suite() {
    bool all_ok = true;
    std::uint64_t total_nodes = 0;
    auto suite_start = std::chrono::steady_clock::now();

    for (const auto& tc : kSuite) {
        Board b;
        b.set_fen(tc.fen);
        Key initial_key = b.hash_key();

        auto t0 = std::chrono::steady_clock::now();
        std::uint64_t got = count(b, tc.depth);
        auto t1 = std::chrono::steady_clock::now();

        bool hash_ok = (b.hash_key() == initial_key) && (b.hash_key() == b.compute_hash_key());
        bool ok = (got == tc.expected) && hash_ok;
        all_ok = all_ok && ok;
        total_nodes += got;

        double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
        std::cout << (ok ? "[PASS] " : "[FAIL] ")
                  << tc.name << " d" << tc.depth
                  << ": got=" << got << " expected=" << tc.expected
                  << (hash_ok ? "" : " [HASH MISMATCH]")
                  << " (" << static_cast<int>(ms) << " ms)\n";
    }

    auto suite_end = std::chrono::steady_clock::now();
    double secs = std::chrono::duration<double>(suite_end - suite_start).count();
    std::uint64_t nps = secs > 0.0 ? static_cast<std::uint64_t>(total_nodes / secs) : 0;

    std::cout << "\nPerft suite " << (all_ok ? "PASSED" : "FAILED")
              << " — " << total_nodes << " nodes in "
              << secs << " s (" << nps << " nps)\n" << std::flush;
    return all_ok;
}

} // namespace perft
} // namespace rohu
