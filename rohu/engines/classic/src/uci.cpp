#include "uci.hpp"
#include "board.hpp"
#include "eval.hpp"
#include "fragility.hpp"
#include "movegen.hpp"
#include "perft.hpp"
#include "search.hpp"
#ifdef ROHU_JOINT
#include "joint_uci.hpp"
#endif

#if defined(_WIN32) && defined(__GLIBCXX__) && !defined(_GLIBCXX_HAS_GTHREADS)
#define ROHU_WIN_THREAD
#include <windows.h>
#include <process.h>
#else
#include <thread>
#endif
#include <iostream>
#include <sstream>
#include <string>

namespace rohu {
namespace uci {

namespace {

void cmd_uci() {
#ifdef ROHU_JOINT
    joint::identify();
    std::cout << "option name Hash type spin default 8 min 1 max 64\nuciok\n" << std::flush;
    return;
#endif
    std::cout << "id name Rohu 0.8\n"
              << "id author Rohu Project\n"
              // Fast-Tier search options
              << "option name Hash type spin default 8 min 1 max 64\n"
              << "option name UseTT type check default true\n"
              << "option name UsePVS type check default true\n"
              << "option name UseAspiration type check default true\n"
              << "option name UseNMP type check default true\n"
              << "option name UseFutility type check default true\n"
              << "option name UseLMR type check default true\n"
              // Smart-Tier entropy options (scaled ints for UCI spin precision)
              << "option name UseEntropy type check default false\n"
              << "option name EntropyLambda type spin default 20 min 0 max 200\n"
              << "option name EntropyScale type spin default 350 min 50 max 1000\n"
              << "option name EntropyAlphaM type spin default 10 min 0 max 50\n"
              << "option name EntropyAlphaT type spin default 15 min 0 max 50\n"
              // Smart-Tier fragility & closed-loop control options
              << "option name UseFragility type check default false\n"
              << "option name FragilityWeight type spin default 40 min 0 max 400\n"
              << "option name FragilityThreshold type spin default 25 min 5 max 100\n"
              << "option name UseFragilityTime type check default false\n"
              << "option name UseAdaptiveLMR type check default true\n"
              << "option name UseIncrementalGraph type check default false\n"
              << "option name UseGraphTactics type check default false\n"
              << "option name UseAdaptiveEntropy type check default false\n"
              << "option name UseIntervalEntropy type check default false\n"
              << "option name UseSelectiveEntropy type check default false\n"
              << "option name UseDynamicGraph type check default false\n"
              << "option name ReuseReplies type check default true\n"
              << "option name UseGraphOrder type check default false\n"
              << "option name UseGraphExtensions type check default false\n"
              << "option name UseShannon type check default false\n"
              << "option name ShannonWeight type spin default 15 min 0 max 100\n"
              // Shared reply search and Softmin options
              << "option name UseSoftmin type check default false\n"
              << "option name SoftminGamma type spin default 30 min 0 max 100\n"
              << "option name SoftminTau type spin default 40 min 5 max 200\n"
              << "option name SoftminK type spin default 4 min 2 max 8\n"
              << "option name SoftminJ type spin default 4 min 2 max 8\n"
              << "option name SoftminWindow type spin default 50 min 5 max 200\n"
              << "option name WeightsFile type string default <empty>\n"
              << "uciok\n" << std::flush;
}

bool parse_bool(const std::string& val) {
    return val == "true" || val == "1";
}

bool parse_int(const std::string& val, int& out) {
    if (val.empty()) return false;
    try {
        out = std::stoi(val);
        return true;
    } catch (...) {
        return false;
    }
}

void cmd_setoption(std::istringstream& iss) {
    std::string token, name, value;
    while (iss >> token) {
        if (token == "name") {
            while (iss >> token && token != "value") {
                if (!name.empty()) name += ' ';
                name += token;
            }
            if (token == "value") {
                while (iss >> token) {
                    if (!value.empty()) value += ' ';
                    value += token;
                }
            }
            break;
        }
    }

    SearchOptions opts = search::options();
    eval::EntropyOptions eopts = eval::entropy_options();
    int iv = 0;
#ifdef ROHU_JOINT
    if (parse_int(value, iv) && joint::configure(name, iv)) return;
#endif

    if (name == "Hash" && parse_int(value, iv)) {
        opts.hash_mb = iv;
        search::set_options(opts);
    } else if (name == "UseTT") {
        opts.use_tt = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UsePVS") {
        opts.use_pvs = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseAspiration") {
        opts.use_aspiration = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseNMP") {
        opts.use_nmp = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseFutility") {
        opts.use_futility = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseLMR") {
        opts.use_lmr = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseEntropy") {
        eopts.enabled = parse_bool(value);
        eval::set_entropy_options(eopts);
    } else if (name == "EntropyLambda" && parse_int(value, iv)) {
        eopts.lambda = static_cast<double>(iv) / 10.0;
        eval::set_entropy_options(eopts);
    } else if (name == "EntropyScale" && parse_int(value, iv)) {
        eopts.scale = static_cast<double>(std::max(50, iv));
        eval::set_entropy_options(eopts);
    } else if (name == "EntropyAlphaM" && parse_int(value, iv)) {
        eopts.alpha_m = static_cast<double>(iv) / 10.0;
        eval::set_entropy_options(eopts);
    } else if (name == "EntropyAlphaT" && parse_int(value, iv)) {
        eopts.alpha_t = static_cast<double>(iv) / 10.0;
        eval::set_entropy_options(eopts);
    } else if (name == "UseFragility") {
        opts.use_fragility = parse_bool(value);
        search::set_options(opts);
    } else if (name == "FragilityWeight" && parse_int(value, iv)) {
        opts.fragility_weight = static_cast<double>(iv);
        search::set_options(opts);
    } else if (name == "FragilityThreshold" && parse_int(value, iv)) {
        opts.fragility_threshold = static_cast<double>(std::max(5, iv)) / 100.0;
        search::set_options(opts);
    } else if (name == "UseFragilityTime") {
        opts.use_fragility_time = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseAdaptiveLMR") {
        opts.use_adaptive_lmr = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseIncrementalGraph") {
        opts.incremental_graph = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseGraphTactics") {
        opts.graph_tactics = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseAdaptiveEntropy") {
        opts.adaptive_entropy = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseIntervalEntropy") {
        opts.interval_entropy = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseSelectiveEntropy") {
        opts.selective_entropy = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseDynamicGraph") {
        opts.dynamic_graph = parse_bool(value);
        search::set_options(opts);
    } else if (name == "ReuseReplies") {
        opts.reuse_replies = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseGraphOrder") {
        opts.graph_order = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseGraphExtensions") {
        opts.graph_extend = parse_bool(value);
        search::set_options(opts);
    } else if (name == "UseShannon") {
        opts.use_shannon = parse_bool(value);
        search::set_options(opts);
    } else if (name == "ShannonWeight" && parse_int(value, iv)) {
        opts.shannon_weight = std::max(0, std::min(100, iv));
        search::set_options(opts);
    } else if (name == "UseSoftmin") {
        opts.use_softmin = parse_bool(value);
        search::set_options(opts);
    } else if (name == "SoftminGamma" && parse_int(value, iv)) {
        opts.softmin_gamma = static_cast<double>(std::max(0, std::min(100, iv))) / 100.0;
        search::set_options(opts);
    } else if (name == "SoftminTau" && parse_int(value, iv)) {
        opts.softmin_tau = static_cast<double>(std::max(5, iv));
        search::set_options(opts);
    } else if (name == "SoftminK" && parse_int(value, iv)) {
        opts.softmin_k = std::max(2, std::min(8, iv));
        search::set_options(opts);
    } else if (name == "SoftminJ" && parse_int(value, iv)) {
        opts.softmin_j = std::max(2, std::min(8, iv));
        search::set_options(opts);
    } else if (name == "SoftminWindow" && parse_int(value, iv)) {
        opts.softmin_window_cp = std::max(5, iv);
        search::set_options(opts);
    } else if (name == "WeightsFile" && !value.empty() && value != "<empty>") {
        if (!eval::load_weights_file(value)) {
            std::cout << "info string failed to load weights file: " << value << "\n" << std::flush;
        } else {
            std::cout << "info string loaded weights file: " << value << "\n" << std::flush;
        }
    }
}

void cmd_position(Board& board, std::istringstream& iss) {
    std::string token;
    if (!(iss >> token)) return;

    if (token == "startpos") {
        board.set_fen(STARTPOS_FEN);
        iss >> token; // optionally consume "moves"
    } else if (token == "fen") {
        std::string fen;
        while (iss >> token && token != "moves") {
            if (!fen.empty()) fen += ' ';
            fen += token;
        }
        board.set_fen(fen);
    }

    if (token == "moves") {
        while (iss >> token) {
            Move m = board.parse_uci_move(token);
            if (m.is_null()) break;
            board.make_move(m);
        }
    }
}

// Only one worker touches search tables. Join it before changing any engine state.
struct Worker {
    Board position;
    SearchLimits limits;
    std::atomic<bool> cancel{false};
#ifdef ROHU_WIN_THREAD
    HANDLE handle = nullptr;
    static unsigned __stdcall entry(void* data) {
        static_cast<Worker*>(data)->run();
        return 0;
    }
#else
    std::thread thread;
#endif
    void run() {
#ifdef ROHU_JOINT
        joint::play(position, limits);
#else
        search::go(position, limits, true);
#endif
    }
    void start(const Board& board, SearchLimits request) {
        position = board;
        limits = request;
        cancel.store(false);
        limits.cancel = &cancel;
#ifdef ROHU_WIN_THREAD
        handle = reinterpret_cast<HANDLE>(_beginthreadex(nullptr, 0, entry, this, 0, nullptr));
        if (!handle) {
            cancel.store(true);
            run();
        }
#else
        thread = std::thread(&Worker::run, this);
#endif
    }
    void join(bool stop = true) {
        if (stop) cancel.store(true);
#ifdef ROHU_WIN_THREAD
        if (handle) {
            WaitForSingleObject(handle, INFINITE);
            CloseHandle(handle);
            handle = nullptr;
        }
#else
        if (thread.joinable()) thread.join();
#endif
    }
    ~Worker() { join(); }
};

void cmd_go(Board& board, std::istringstream& iss, Worker& worker) {
    SearchLimits limits;
    std::int64_t wtime = -1, btime = -1, winc = 0, binc = 0;

    std::string token;
    while (iss >> token) {
        if (token == "perft") {
            int depth = 1;
            iss >> depth;
            perft::divide(board, depth);
            return;
        } else if (token == "depth") {
            iss >> limits.max_depth;
        } else if (token == "movetime") {
            iss >> limits.movetime_ms;
        } else if (token == "wtime") {
            iss >> wtime;
        } else if (token == "btime") {
            iss >> btime;
        } else if (token == "winc") {
            iss >> winc;
        } else if (token == "binc") {
            iss >> binc;
        } else if (token == "movestogo") {
            iss >> limits.movestogo;
        } else if (token == "nodes") {
            iss >> limits.max_nodes;
        } else if (token == "infinite") {
            limits.infinite = true;
        }
    }

    if (board.side_to_move() == WHITE && wtime >= 0) {
        limits.time_left_ms = wtime;
        limits.inc_ms = winc;
    } else if (board.side_to_move() == BLACK && btime >= 0) {
        limits.time_left_ms = btime;
        limits.inc_ms = binc;
    }

    worker.start(board, limits);
}

} // namespace

void loop() {
    Worker worker;
    Board board;
    std::string line;

    std::cin.tie(nullptr);
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;

        std::istringstream iss(line);
        std::string cmd;
        if (!(iss >> cmd)) continue;

        if (cmd != "isready") worker.join();
        if (cmd == "uci") {
            cmd_uci();
        } else if (cmd == "isready") {
            search::write_line("readyok");
        } else if (cmd == "ucinewgame") {
            board.set_fen(STARTPOS_FEN);
            search::clear_tables();
        } else if (cmd == "position") {
            cmd_position(board, iss);
        } else if (cmd == "go") {
            cmd_go(board, iss, worker);
        } else if (cmd == "setoption") {
            cmd_setoption(iss);
            search::clear_tables();
        } else if (cmd == "stop") {
            continue; // joined above
        } else if (cmd == "d") {
            std::cout << board.pretty() << std::flush;
        } else if (cmd == "eval") {
            eval::EntropyMetrics ent = eval::compute_entropy(board);
            std::cout << "Static HCE: " << eval::evaluate_hce(board) << " cp"
                      << " | Leaf eval: " << eval::evaluate(board) << " cp"
                      << " | H_fast=" << ent.h_fast
                      << " (M_opp=" << ent.opp_mobility
                      << ", T=" << ent.tension_pairs << ")\n" << std::flush;
        } else if (cmd == "fragility") {
            fragility::FragilityReport rf = fragility::analyze(board, board.side_to_move());
            std::cout << fragility::format_detailed(board, rf) << std::flush;
        } else if (cmd == "status") {
            MoveList legal;
            movegen::generate_legal(board, legal);
            bool chk = board.in_check();
            bool rep = board.is_repetition();
            bool insuff = board.insufficient_material();
            std::cout << "status"
                      << " legal=" << legal.count
                      << " check=" << (chk ? 1 : 0)
                      << " rep=" << (rep ? 1 : 0)
                      << " hmc=" << board.halfmove_clock()
                      << " insuff=" << (insuff ? 1 : 0)
                      << " stm=" << (board.side_to_move() == WHITE ? 'w' : 'b')
                      << "\n" << std::flush;
        } else if (cmd == "perft") {
            int depth = 1;
            if (iss >> depth) perft::divide(board, depth);
            else perft::run_suite();
        } else if (cmd == "quit") {
            break;
        }
    }
    worker.join(worker.limits.infinite);
}

} // namespace uci
} // namespace rohu
