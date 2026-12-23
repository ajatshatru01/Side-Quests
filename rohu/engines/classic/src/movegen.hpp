#pragma once

#include "types.hpp"

namespace rohu {

class Board;

struct MoveList {
    Move moves[MAX_MOVES];
    int count = 0;

    void push(Move m) { moves[count++] = m; }
    void clear() { count = 0; }
    Move& operator[](int i) { return moves[i]; }
    const Move& operator[](int i) const { return moves[i]; }
    Move* begin() { return moves; }
    Move* end() { return moves + count; }
    const Move* begin() const { return moves; }
    const Move* end() const { return moves + count; }
};

namespace movegen {

void generate_pseudo_legal(const Board& board, MoveList& list, bool captures_only = false);
void generate_legal(const Board& board, MoveList& list, bool captures_only = false);

} // namespace movegen

} // namespace rohu
