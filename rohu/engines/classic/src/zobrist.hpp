#pragma once

#include "types.hpp"

namespace rohu {

namespace zobrist {

extern Key piece_keys[PIECE_NB][SQUARE_NB];
extern Key castling_keys[16];
extern Key ep_file_keys[8];
extern Key side_key;

void init();

} // namespace zobrist

} // namespace rohu
