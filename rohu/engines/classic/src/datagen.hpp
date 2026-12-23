#pragma once

#include <cstdint>
#include <string>

namespace rohu {
namespace datagen {

// Generates quiet labeled positions via randomized-opening self-play.
// Line format: "<fen> | <result_white> | <score_white_cp>"
bool generate_epd(int num_games, int depth, const std::string& out_path, std::uint64_t seed = 20261222ULL);

// Extracts sparse Texel feature traces directly from Rohu's HCE for exact Adam tuning.
bool extract_texel_traces(const std::string& in_epd, const std::string& out_path);

} // namespace datagen
} // namespace rohu
