#include "attacks.hpp"
#include "datagen.hpp"
#include "perft.hpp"
#include "search.hpp"
#include "uci.hpp"
#include "zobrist.hpp"

#include <cstdlib>
#include <cstring>
#include <iostream>

int main(int argc, char* argv[]) {
    rohu::zobrist::init();
    rohu::attacks::init();
    rohu::search::init();

    if (argc > 1 && std::strcmp(argv[1], "--perft") == 0) {
        return rohu::perft::run_suite() ? 0 : 1;
    }
    if (argc >= 5 && std::strcmp(argv[1], "--gendata") == 0) {
        int games = std::atoi(argv[2]);
        int depth = std::atoi(argv[3]);
        const char* out_path = argv[4];
        std::uint64_t seed = (argc >= 6) ? static_cast<std::uint64_t>(std::strtoull(argv[5], nullptr, 10)) : 20261222ULL;
        return rohu::datagen::generate_epd(games, depth, out_path, seed) ? 0 : 1;
    }
    if (argc >= 4 && std::strcmp(argv[1], "--texel-extract") == 0) {
        return rohu::datagen::extract_texel_traces(argv[2], argv[3]) ? 0 : 1;
    }

    rohu::uci::loop();
    return 0;
}
