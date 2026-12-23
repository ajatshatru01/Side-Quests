#pragma once

#include "board.hpp"

#include <cstdint>

namespace rohu {

namespace perft {

std::uint64_t count(Board& board, int depth);
void divide(Board& board, int depth);
bool run_suite();

} // namespace perft

} // namespace rohu
