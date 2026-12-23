#include "movegen.hpp"
#include "attacks.hpp"
#include "board.hpp"

namespace rohu {
namespace movegen {

namespace {

inline void add_promotions(MoveList& list, Square from, Square to, bool is_capture) {
    if (is_capture) {
        list.push(Move(from, to, MF_PROMO_CAP_Q));
        list.push(Move(from, to, MF_PROMO_CAP_R));
        list.push(Move(from, to, MF_PROMO_CAP_B));
        list.push(Move(from, to, MF_PROMO_CAP_N));
    } else {
        list.push(Move(from, to, MF_PROMO_Q));
        list.push(Move(from, to, MF_PROMO_R));
        list.push(Move(from, to, MF_PROMO_B));
        list.push(Move(from, to, MF_PROMO_N));
    }
}

void generate_pawns(const Board& board, Color us, MoveList& list, bool captures_only) {
    Color them = ~us;
    Bitboard pawns = board.pieces_bb(us, PAWN);
    Bitboard empty = ~board.occupancy_all();
    Bitboard enemies = board.occupancy(them);
    Square ep = board.ep_square();

    if (us == WHITE) {
        // Pushes
        Bitboard single_push = (pawns << 8) & empty;
        Bitboard promo_push = single_push & RANK_8_BB;
        Bitboard quiet_push = single_push & ~RANK_8_BB;

        if (!captures_only) {
            Bitboard b = quiet_push;
            while (b) {
                Square to = pop_lsb(b);
                list.push(Move(static_cast<Square>(to - 8), to, MF_QUIET));
            }
            Bitboard double_push = ((single_push & RANK_3_BB) << 8) & empty;
            while (double_push) {
                Square to = pop_lsb(double_push);
                list.push(Move(static_cast<Square>(to - 16), to, MF_DOUBLE_PUSH));
            }
        }
        // Promotions are always generated even in captures_only mode (for qsearch)
        while (promo_push) {
            Square to = pop_lsb(promo_push);
            add_promotions(list, static_cast<Square>(to - 8), to, false);
        }

        // Captures
        Bitboard cap_left = ((pawns << 7) & ~FILE_H_BB) & enemies;
        Bitboard cap_right = ((pawns << 9) & ~FILE_A_BB) & enemies;

        Bitboard b = cap_left;
        while (b) {
            Square to = pop_lsb(b);
            Square from = static_cast<Square>(to - 7);
            if (rank_of(to) == 7) add_promotions(list, from, to, true);
            else list.push(Move(from, to, MF_CAPTURE));
        }
        b = cap_right;
        while (b) {
            Square to = pop_lsb(b);
            Square from = static_cast<Square>(to - 9);
            if (rank_of(to) == 7) add_promotions(list, from, to, true);
            else list.push(Move(from, to, MF_CAPTURE));
        }

        // En passant
        if (ep != SQ_NONE) {
            Bitboard ep_attackers = attacks::pawn_attacks(BLACK, ep) & pawns;
            while (ep_attackers) {
                Square from = pop_lsb(ep_attackers);
                list.push(Move(from, ep, MF_EN_PASSANT));
            }
        }
    } else {
        // BLACK pawns
        Bitboard single_push = (pawns >> 8) & empty;
        Bitboard promo_push = single_push & RANK_1_BB;
        Bitboard quiet_push = single_push & ~RANK_1_BB;

        if (!captures_only) {
            Bitboard b = quiet_push;
            while (b) {
                Square to = pop_lsb(b);
                list.push(Move(static_cast<Square>(to + 8), to, MF_QUIET));
            }
            Bitboard double_push = ((single_push & RANK_6_BB) >> 8) & empty;
            while (double_push) {
                Square to = pop_lsb(double_push);
                list.push(Move(static_cast<Square>(to + 16), to, MF_DOUBLE_PUSH));
            }
        }
        while (promo_push) {
            Square to = pop_lsb(promo_push);
            add_promotions(list, static_cast<Square>(to + 8), to, false);
        }

        Bitboard cap_left = ((pawns >> 9) & ~FILE_H_BB) & enemies;
        Bitboard cap_right = ((pawns >> 7) & ~FILE_A_BB) & enemies;

        Bitboard b = cap_left;
        while (b) {
            Square to = pop_lsb(b);
            Square from = static_cast<Square>(to + 9);
            if (rank_of(to) == 0) add_promotions(list, from, to, true);
            else list.push(Move(from, to, MF_CAPTURE));
        }
        b = cap_right;
        while (b) {
            Square to = pop_lsb(b);
            Square from = static_cast<Square>(to + 7);
            if (rank_of(to) == 0) add_promotions(list, from, to, true);
            else list.push(Move(from, to, MF_CAPTURE));
        }

        if (ep != SQ_NONE) {
            Bitboard ep_attackers = attacks::pawn_attacks(WHITE, ep) & pawns;
            while (ep_attackers) {
                Square from = pop_lsb(ep_attackers);
                list.push(Move(from, ep, MF_EN_PASSANT));
            }
        }
    }
}

void generate_castling(const Board& board, Color us, MoveList& list) {
    Color them = ~us;
    std::uint8_t cr = board.castling_rights();
    Bitboard occ = board.occupancy_all();

    if (us == WHITE) {
        if ((cr & WHITE_OO)
            && !(occ & (square_bb(SQ_F1) | square_bb(SQ_G1)))
            && !board.is_square_attacked(SQ_E1, them)
            && !board.is_square_attacked(SQ_F1, them)
            && !board.is_square_attacked(SQ_G1, them)) {
            list.push(Move(SQ_E1, SQ_G1, MF_CASTLE_K));
        }
        if ((cr & WHITE_OOO)
            && !(occ & (square_bb(SQ_B1) | square_bb(SQ_C1) | square_bb(SQ_D1)))
            && !board.is_square_attacked(SQ_E1, them)
            && !board.is_square_attacked(SQ_D1, them)
            && !board.is_square_attacked(SQ_C1, them)) {
            list.push(Move(SQ_E1, SQ_C1, MF_CASTLE_Q));
        }
    } else {
        if ((cr & BLACK_OO)
            && !(occ & (square_bb(SQ_F8) | square_bb(SQ_G8)))
            && !board.is_square_attacked(SQ_E8, them)
            && !board.is_square_attacked(SQ_F8, them)
            && !board.is_square_attacked(SQ_G8, them)) {
            list.push(Move(SQ_E8, SQ_G8, MF_CASTLE_K));
        }
        if ((cr & BLACK_OOO)
            && !(occ & (square_bb(SQ_B8) | square_bb(SQ_C8) | square_bb(SQ_D8)))
            && !board.is_square_attacked(SQ_E8, them)
            && !board.is_square_attacked(SQ_D8, them)
            && !board.is_square_attacked(SQ_C8, them)) {
            list.push(Move(SQ_E8, SQ_C8, MF_CASTLE_Q));
        }
    }
}

} // namespace

void generate_pseudo_legal(const Board& board, MoveList& list, bool captures_only) {
    list.clear();
    Color us = board.side_to_move();
    Color them = ~us;
    Bitboard occ = board.occupancy_all();
    Bitboard enemies = board.occupancy(them);
    Bitboard targets = captures_only ? enemies : ~board.occupancy(us);

    generate_pawns(board, us, list, captures_only);

    // Knights
    Bitboard knights = board.pieces_bb(us, KNIGHT);
    while (knights) {
        Square from = pop_lsb(knights);
        Bitboard atk = attacks::knight_attacks(from) & targets;
        while (atk) {
            Square to = pop_lsb(atk);
            list.push(Move(from, to, (enemies & square_bb(to)) ? MF_CAPTURE : MF_QUIET));
        }
    }

    // Bishops
    Bitboard bishops = board.pieces_bb(us, BISHOP);
    while (bishops) {
        Square from = pop_lsb(bishops);
        Bitboard atk = attacks::bishop_attacks(from, occ) & targets;
        while (atk) {
            Square to = pop_lsb(atk);
            list.push(Move(from, to, (enemies & square_bb(to)) ? MF_CAPTURE : MF_QUIET));
        }
    }

    // Rooks
    Bitboard rooks = board.pieces_bb(us, ROOK);
    while (rooks) {
        Square from = pop_lsb(rooks);
        Bitboard atk = attacks::rook_attacks(from, occ) & targets;
        while (atk) {
            Square to = pop_lsb(atk);
            list.push(Move(from, to, (enemies & square_bb(to)) ? MF_CAPTURE : MF_QUIET));
        }
    }

    // Queens
    Bitboard queens = board.pieces_bb(us, QUEEN);
    while (queens) {
        Square from = pop_lsb(queens);
        Bitboard atk = attacks::queen_attacks(from, occ) & targets;
        while (atk) {
            Square to = pop_lsb(atk);
            list.push(Move(from, to, (enemies & square_bb(to)) ? MF_CAPTURE : MF_QUIET));
        }
    }

    // King
    Square ksq = board.king_square(us);
    if (ksq != SQ_NONE) {
        Bitboard atk = attacks::king_attacks(ksq) & targets;
        while (atk) {
            Square to = pop_lsb(atk);
            list.push(Move(ksq, to, (enemies & square_bb(to)) ? MF_CAPTURE : MF_QUIET));
        }
        if (!captures_only) {
            generate_castling(board, us, list);
        }
    }
}

void generate_legal(const Board& board, MoveList& list, bool captures_only) {
    MoveList pseudo;
    generate_pseudo_legal(board, pseudo, captures_only);
    list.clear();
    Board copy = board;
    for (int i = 0; i < pseudo.count; ++i) {
        Move m = pseudo[i];
        if (copy.make_move(m)) {
            list.push(m);
            copy.unmake_move(m);
        }
    }
}

} // namespace movegen
} // namespace rohu
