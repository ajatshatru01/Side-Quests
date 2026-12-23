#pragma once

#include "types.hpp"
#include "zobrist.hpp"

#include <array>
#include <string>
#include <vector>

namespace rohu {

struct StateInfo {
    Key hash_key = 0;
    std::uint8_t castling = NO_CASTLING;
    Square ep_square = SQ_NONE;
    int halfmove_clock = 0;
    Piece captured = NO_PIECE;
};

class Board {
public:
    Board();

    bool set_fen(const std::string& fen);
    std::string to_fen() const;
    std::string pretty() const;

    // Bitboard accessors
    Bitboard pieces_bb(Piece p) const { return bb_[piece_to_bb_index(p)]; }
    Bitboard pieces_bb(Color c, PieceType pt) const { return bb_[(c == WHITE ? 0 : 6) + (pt - 1)]; }
    Bitboard occupancy(Color c) const { return occ_[c]; }
    Bitboard occupancy_all() const { return occ_all_; }
    Piece piece_on(Square s) const { return mailbox_[s]; }

    Color side_to_move() const { return side_; }
    std::uint8_t castling_rights() const { return castling_; }
    Square ep_square() const { return ep_square_; }
    int halfmove_clock() const { return halfmove_clock_; }
    int fullmove_number() const { return fullmove_number_; }
    Key hash_key() const { return hash_key_; }

    Square king_square(Color c) const {
        Bitboard k = pieces_bb(c, KING);
        return k ? lsb(k) : SQ_NONE;
    }

    bool is_square_attacked(Square s, Color by_color) const;
    bool in_check(Color c) const { return is_square_attacked(king_square(c), ~c); }
    bool in_check() const { return in_check(side_); }

    // Incremental Zobrist verification helper
    Key compute_hash_key() const;
    bool is_repetition() const;
    bool insufficient_material() const;
    bool has_non_pawn_material(Color c) const {
        return (pieces_bb(c, KNIGHT) | pieces_bb(c, BISHOP) |
                pieces_bb(c, ROOK)   | pieces_bb(c, QUEEN)) != 0;
    }

    // Returns true if the move is legal (does not leave own king in check).
    // If false, the board state is automatically restored.
    bool make_move(Move m);
    void unmake_move(Move m);

    void make_null_move();
    void unmake_null_move();

    // Parses a UCI move string (e.g., "e2e4", "e7e8q") into a legal Move if valid.
    Move parse_uci_move(const std::string& uci) const;

private:
    bool legal_ep_available() const;
    void clear();
    void put_piece(Piece p, Square s);
    void remove_piece(Square s);
    void move_piece(Square from, Square to);

    std::array<Bitboard, 12> bb_{};
    std::array<Bitboard, 2> occ_{};
    Bitboard occ_all_ = 0;
    std::array<Piece, SQUARE_NB> mailbox_{};

    Color side_ = WHITE;
    std::uint8_t castling_ = NO_CASTLING;
    Square ep_square_ = SQ_NONE;
    int halfmove_clock_ = 0;
    int fullmove_number_ = 1;
    Key hash_key_ = 0;

    std::vector<StateInfo> history_;
};

} // namespace rohu
