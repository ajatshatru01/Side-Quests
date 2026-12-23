#include "zobrist.hpp"

namespace rohu {
namespace zobrist {

Key piece_keys[PIECE_NB][SQUARE_NB] = {};
Key castling_keys[16] = {};
Key ep_file_keys[8] = {};
Key side_key = 0;

namespace {

std::uint64_t splitmix64(std::uint64_t& state) {
    std::uint64_t z = (state += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

} // namespace

void init() {
    std::uint64_t seed = 0x20261222A1B2C3D4ULL;

    for (int p = 0; p < PIECE_NB; ++p) {
        for (int sq = 0; sq < SQUARE_NB; ++sq) {
            piece_keys[p][sq] = (p == NO_PIECE) ? 0ULL : splitmix64(seed);
        }
    }
    for (int c = 0; c < 16; ++c) {
        castling_keys[c] = splitmix64(seed);
    }
    for (int f = 0; f < 8; ++f) {
        ep_file_keys[f] = splitmix64(seed);
    }
    side_key = splitmix64(seed);
}

} // namespace zobrist
} // namespace rohu
