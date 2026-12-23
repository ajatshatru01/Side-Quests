#include "datagen.hpp"
#include "board.hpp"
#include "eval.hpp"
#include "movegen.hpp"
#include "search.hpp"

#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace rohu {
namespace datagen {

namespace {

std::uint64_t xorshift64(std::uint64_t& s) {
    s ^= s >> 12;
    s ^= s << 25;
    s ^= s >> 27;
    return s * 0x2545F4914F6CDD1DULL;
}

struct PendingSample {
    std::string fen;
    int score_white_cp = 0;
};

} // namespace

bool generate_epd(int num_games, int depth, const std::string& out_path, std::uint64_t seed) {
    std::ofstream out(out_path);
    if (!out) {
        std::cerr << "Failed to open output file: " << out_path << "\n";
        return false;
    }

    // Save and use clean fast classical config for dataset generation
    SearchOptions saved_sopts = search::options();
    eval::EntropyOptions saved_eopts = eval::entropy_options();

    SearchOptions fast_opts = saved_sopts;
    fast_opts.hash_mb = 4;
    fast_opts.use_fragility = false;
    fast_opts.use_fragility_time = false;
    fast_opts.use_adaptive_lmr = false;
    fast_opts.use_softmin = false;
    search::set_options(fast_opts);

    eval::EntropyOptions no_ent = saved_eopts;
    no_ent.enabled = false;
    eval::set_entropy_options(no_ent);

    std::uint64_t rng = seed ? seed : 20261222ULL;
    std::size_t total_samples = 0;
    int white_wins = 0, black_wins = 0, draws = 0;

    SearchLimits limits;
    limits.max_depth = std::max(1, depth);

    for (int g = 0; g < num_games; ++g) {
        Board board;
        search::clear_tables();

        int random_plies = 4 + static_cast<int>(xorshift64(rng) % 5); // 4..8 plies
        bool aborted = false;
        for (int p = 0; p < random_plies; ++p) {
            MoveList legal;
            movegen::generate_legal(board, legal);
            if (legal.count == 0) {
                aborted = true;
                break;
            }
            std::size_t pick = static_cast<std::size_t>(xorshift64(rng) % static_cast<std::uint64_t>(legal.count));
            board.make_move(legal[static_cast<int>(pick)]);
        }
        if (aborted) continue;

        std::vector<PendingSample> samples;
        double result_white = 0.5;
        int resign_streak_w = 0;
        int resign_streak_b = 0;

        for (int ply = random_plies; ply < 180; ++ply) {
            MoveList legal;
            movegen::generate_legal(board, legal);
            if (legal.count == 0) {
                if (board.in_check()) {
                    result_white = (board.side_to_move() == WHITE) ? 0.0 : 1.0;
                } else {
                    result_white = 0.5;
                }
                break;
            }

            if (board.halfmove_clock() >= 100 || board.is_repetition() || board.insufficient_material()) {
                result_white = 0.5;
                break;
            }

            SearchResult res = search::go(board, limits, false);
            if (res.best_move.is_null()) break;

            int score_white = (board.side_to_move() == WHITE) ? res.score : -res.score;

            // Collect strictly quiet positions (not in check, quiet best move, non-mate score)
            if (ply >= 8 && !board.in_check()
                && !res.best_move.is_capture() && !res.best_move.is_promotion()
                && std::abs(res.score) < eval::MATE_BOUND) {
                samples.push_back({ board.to_fen(), score_white });
            }

            // Simple adjudication to avoid dragging decided games
            if (score_white >= 850) {
                ++resign_streak_w;
                resign_streak_b = 0;
                if (resign_streak_w >= 5) {
                    result_white = 1.0;
                    break;
                }
            } else if (score_white <= -850) {
                ++resign_streak_b;
                resign_streak_w = 0;
                if (resign_streak_b >= 5) {
                    result_white = 0.0;
                    break;
                }
            } else {
                resign_streak_w = 0;
                resign_streak_b = 0;
            }

            board.make_move(res.best_move);
        }

        if (result_white == 1.0) ++white_wins;
        else if (result_white == 0.0) ++black_wins;
        else ++draws;

        out << std::fixed << std::setprecision(1);
        out << "#GAME " << g << "\n";
        for (const auto& s : samples) {
            out << s.fen << " | " << result_white << " | " << s.score_white_cp << "\n";
        }
        total_samples += samples.size();

        if ((g + 1) % 25 == 0 || g + 1 == num_games) {
            std::cout << "[gendata] games=" << (g + 1) << "/" << num_games
                      << " samples=" << total_samples
                      << " W/D/L=" << white_wins << "/" << draws << "/" << black_wins
                      << "\n" << std::flush;
        }
    }

    search::set_options(saved_sopts);
    eval::set_entropy_options(saved_eopts);
    return true;
}

bool extract_texel_traces(const std::string& in_epd, const std::string& out_path) {
    std::ifstream in(in_epd);
    if (!in) {
        std::cerr << "Failed to open EPD input: " << in_epd << "\n";
        return false;
    }
    std::ofstream out(out_path);
    if (!out) {
        std::cerr << "Failed to open trace output: " << out_path << "\n";
        return false;
    }

    // Emit default prior weights as line 1 so Python tuner has exact baseline with zero drift
    auto defaults = eval::get_default_weights();
    out << "#DEFAULTS\t";
    for (int i = 0; i < eval::TEXEL_NUM_FEATURES; ++i) {
        if (i > 0) out << ' ';
        out << defaults[static_cast<std::size_t>(i)];
    }
    out << "\n";

    std::string line;
    std::size_t count = 0;
    double max_parity_err = 0.0;

    out << std::setprecision(6);
    while (std::getline(in, line)) {
        if (line.rfind("#GAME ", 0) == 0) out << line << "\n";
        if (line.empty() || line[0] == '#') continue;

        auto p1 = line.find('|');
        if (p1 == std::string::npos) continue;
        std::string fen = line.substr(0, p1);
        while (!fen.empty() && fen.back() == ' ') fen.pop_back();

        auto p2 = line.find('|', p1 + 1);
        double result_w = std::stod(line.substr(p1 + 1, (p2 == std::string::npos ? line.size() : p2) - p1 - 1));
        int score_w = (p2 == std::string::npos) ? 0 : std::stoi(line.substr(p2 + 1));

        Board b;
        if (!b.set_fen(fen)) continue;

        eval::TexelTrace tr = eval::extract_texel_trace(b);

        // Verify parity: dot(features, defaults) vs evaluate_hce(b)
        double dot = 0.0;
        for (int i = 0; i < eval::TEXEL_NUM_FEATURES; ++i) {
            dot += tr.features[static_cast<std::size_t>(i)] * defaults[static_cast<std::size_t>(i)];
        }
        double err = std::abs(dot - static_cast<double>(tr.hce_white_cp));
        if (err > max_parity_err) max_parity_err = err;

        out << result_w << '\t' << score_w << '\t' << tr.hce_white_cp
            << '\t' << tr.h_fast << '\t' << tr.opp_mobility << '\t' << tr.tension_pairs << '\t';

        bool first = true;
        for (int i = 0; i < eval::TEXEL_NUM_FEATURES; ++i) {
            double v = tr.features[static_cast<std::size_t>(i)];
            if (std::abs(v) > 1e-9) {
                if (!first) out << ' ';
                out << i << ':' << v;
                first = false;
            }
        }
        out << '\n';
        ++count;
    }

    std::cout << "[texel-extract] extracted=" << count
              << " max_parity_err=" << max_parity_err << " cp\n" << std::flush;
    return true;
}

} // namespace datagen
} // namespace rohu
