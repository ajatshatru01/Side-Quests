#pragma once

#include "types.hpp"

namespace rohu {

namespace attacks {

void init();

Bitboard pawn_attacks(Color c, Square s);
Bitboard knight_attacks(Square s);
Bitboard king_attacks(Square s);
Bitboard bishop_attacks(Square s, Bitboard occ);
Bitboard rook_attacks(Square s, Bitboard occ);
Bitboard queen_attacks(Square s, Bitboard occ);

} // namespace attacks

} // namespace rohu
