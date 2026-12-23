#include "board.hpp"
#include "attacks.hpp"
#include "movegen.hpp"

#include <sstream>

namespace rohu {

namespace {

// Castling rights mask updated by (castling &= CASTLING_UPDATE[from] & CASTLING_UPDATE[to])
constexpr std::uint8_t make_castling_mask(int sq) {
    if (sq == SQ_A1) return static_cast<std::uint8_t>(ALL_CASTLING & ~WHITE_OOO);
    if (sq == SQ_E1) return static_cast<std::uint8_t>(ALL_CASTLING & ~(WHITE_OO | WHITE_OOO));
    if (sq == SQ_H1) return static_cast<std::uint8_t>(ALL_CASTLING & ~WHITE_OO);
    if (sq == SQ_A8) return static_cast<std::uint8_t>(ALL_CASTLING & ~BLACK_OOO);
    if (sq == SQ_E8) return static_cast<std::uint8_t>(ALL_CASTLING & ~(BLACK_OO | BLACK_OOO));
    if (sq == SQ_H8) return static_cast<std::uint8_t>(ALL_CASTLING & ~BLACK_OO);
    return static_cast<std::uint8_t>(ALL_CASTLING);
}

struct CastlingUpdateTable {
    std::uint8_t data[SQUARE_NB]{};
    constexpr CastlingUpdateTable() {
        for (int sq = 0; sq < SQUARE_NB; ++sq) {
            data[sq] = make_castling_mask(sq);
        }
    }
    constexpr std::uint8_t operator[](int sq) const { return data[sq]; }
};

constexpr CastlingUpdateTable CASTLING_UPDATE{};

} // namespace

Board::Board() {
    history_.reserve(256);
    set_fen(STARTPOS_FEN);
}

void Board::clear() {
    bb_.fill(0);
    occ_.fill(0);
    occ_all_ = 0;
    mailbox_.fill(NO_PIECE);
    side_ = WHITE;
    castling_ = NO_CASTLING;
    ep_square_ = SQ_NONE;
    halfmove_clock_ = 0;
    fullmove_number_ = 1;
    hash_key_ = 0;
    history_.clear();
}

void Board::put_piece(Piece p, Square s) {
    Bitboard b = square_bb(s);
    mailbox_[s] = p;
    bb_[piece_to_bb_index(p)] |= b;
    occ_[piece_color(p)] |= b;
    occ_all_ |= b;
    hash_key_ ^= zobrist::piece_keys[p][s];
}

void Board::remove_piece(Square s) {
    Piece p = mailbox_[s];
    Bitboard b = square_bb(s);
    mailbox_[s] = NO_PIECE;
    bb_[piece_to_bb_index(p)] ^= b;
    occ_[piece_color(p)] ^= b;
    occ_all_ ^= b;
    hash_key_ ^= zobrist::piece_keys[p][s];
}

void Board::move_piece(Square from, Square to) {
    Piece p = mailbox_[from];
    Bitboard from_to = square_bb(from) | square_bb(to);
    mailbox_[from] = NO_PIECE;
    mailbox_[to] = p;
    bb_[piece_to_bb_index(p)] ^= from_to;
    occ_[piece_color(p)] ^= from_to;
    occ_all_ ^= from_to;
    hash_key_ ^= zobrist::piece_keys[p][from] ^ zobrist::piece_keys[p][to];
}

bool Board::set_fen(const std::string& fen) {
    clear();

    std::istringstream iss(fen);
    std::string board_part, side_part, castle_part, ep_part;
    if (!(iss >> board_part >> side_part)) return false;
    if (!(iss >> castle_part)) castle_part = "-";
    if (!(iss >> ep_part)) ep_part = "-";
    if (!(iss >> halfmove_clock_)) halfmove_clock_ = 0;
    if (!(iss >> fullmove_number_)) fullmove_number_ = 1;

    int rank = 7;
    int file = 0;
    for (char ch : board_part) {
        if (ch == '/') {
            --rank;
            file = 0;
        } else if (ch >= '1' && ch <= '8') {
            file += ch - '0';
        } else {
            Piece p = char_to_piece(ch);
            if (p == NO_PIECE || rank < 0 || file > 7) return false;
            put_piece(p, make_square(file, rank));
            ++file;
        }
    }

    side_ = (side_part == "b") ? BLACK : WHITE;
    if (side_ == BLACK) hash_key_ ^= zobrist::side_key;

    castling_ = NO_CASTLING;
    for (char ch : castle_part) {
        if (ch == 'K') castling_ |= WHITE_OO;
        else if (ch == 'Q') castling_ |= WHITE_OOO;
        else if (ch == 'k') castling_ |= BLACK_OO;
        else if (ch == 'q') castling_ |= BLACK_OOO;
    }
    hash_key_ ^= zobrist::castling_keys[castling_];

    ep_square_ = (ep_part == "-") ? SQ_NONE : string_to_square(ep_part);
    if (legal_ep_available()) hash_key_ ^= zobrist::ep_file_keys[file_of(ep_square_)];

    return true;
}

std::string Board::to_fen() const {
    std::ostringstream oss;
    for (int r = 7; r >= 0; --r) {
        int empty = 0;
        for (int f = 0; f < 8; ++f) {
            Piece p = mailbox_[make_square(f, r)];
            if (p == NO_PIECE) {
                ++empty;
            } else {
                if (empty > 0) {
                    oss << empty;
                    empty = 0;
                }
                oss << piece_to_char(p);
            }
        }
        if (empty > 0) oss << empty;
        if (r > 0) oss << '/';
    }

    oss << (side_ == WHITE ? " w " : " b ");

    if (castling_ == NO_CASTLING) {
        oss << '-';
    } else {
        if (castling_ & WHITE_OO)  oss << 'K';
        if (castling_ & WHITE_OOO) oss << 'Q';
        if (castling_ & BLACK_OO)  oss << 'k';
        if (castling_ & BLACK_OOO) oss << 'q';
    }

    oss << ' ' << square_to_string(ep_square_)
        << ' ' << halfmove_clock_
        << ' ' << fullmove_number_;

    return oss.str();
}

std::string Board::pretty() const {
    std::ostringstream oss;
    oss << "\n +---+---+---+---+---+---+---+---+\n";
    for (int r = 7; r >= 0; --r) {
        oss << ' ' << (r + 1) << " |";
        for (int f = 0; f < 8; ++f) {
            Piece p = mailbox_[make_square(f, r)];
            oss << ' ' << (p == NO_PIECE ? ' ' : piece_to_char(p)) << " |";
        }
        oss << "\n +---+---+---+---+---+---+---+---+\n";
    }
    oss << "     a   b   c   d   e   f   g   h\n\n";
    oss << "FEN: " << to_fen() << "\n";
    oss << "Key: 0x" << std::hex << hash_key_ << std::dec << "\n";
    return oss.str();
}

Key Board::compute_hash_key() const {
    Key k = 0;
    for (int sq = 0; sq < SQUARE_NB; ++sq) {
        Piece p = mailbox_[sq];
        if (p != NO_PIECE) k ^= zobrist::piece_keys[p][sq];
    }
    if (side_ == BLACK) k ^= zobrist::side_key;
    k ^= zobrist::castling_keys[castling_];
    if (legal_ep_available()) k ^= zobrist::ep_file_keys[file_of(ep_square_)];
    return k;
}

// A nominal en passant target changes repetition rights only for a legal capture.
bool Board::legal_ep_available() const {
    if (ep_square_ == SQ_NONE) return false;
    Bitboard from = attacks::pawn_attacks(~side_, ep_square_) & pieces_bb(side_, PAWN);
    if (!from) return false;
    Square victim = static_cast<Square>(ep_square_ + (side_ == WHITE ? -8 : 8));
    if (victim < 0 || victim >= SQ_NONE || piece_on(victim) != make_piece(~side_, PAWN)
        || piece_on(ep_square_) != NO_PIECE) return false;
    Board trial = *this;
    trial.ep_square_ = SQ_NONE; // avoid recursively hashing this target
    while (from) {
        if (trial.make_move(Move(pop_lsb(from), ep_square_, MF_EN_PASSANT))) return true;
    }
    return false;
}

bool Board::insufficient_material() const {
    if (pieces_bb(WHITE, PAWN) | pieces_bb(BLACK, PAWN) |
        pieces_bb(WHITE, ROOK) | pieces_bb(BLACK, ROOK) |
        pieces_bb(WHITE, QUEEN) | pieces_bb(BLACK, QUEEN)) return false;
    Bitboard knights = pieces_bb(WHITE, KNIGHT) | pieces_bb(BLACK, KNIGHT);
    Bitboard bishops = pieces_bb(WHITE, BISHOP) | pieces_bb(BLACK, BISHOP);
    constexpr Bitboard light = 0x55AA55AA55AA55AAULL;
    if (knights) return popcount(knights | bishops) == 1;
    return !(bishops & light) || !(bishops & ~light);
}

bool Board::is_repetition() const {
    int occurrences = 1;
    int n = static_cast<int>(history_.size());
    int stop = n - halfmove_clock_;
    if (stop < 0) stop = 0;
    for (int i = n - 2; i >= stop; i -= 2) {
        if (history_[i].hash_key == hash_key_ && ++occurrences == 3) return true;
    }
    return false;
}

bool Board::is_square_attacked(Square s, Color by_color) const {
    // Pawns (reverse attack lookup: pawn of by_color attacks s iff a pawn of ~by_color on s would attack it)
    if (attacks::pawn_attacks(~by_color, s) & pieces_bb(by_color, PAWN)) return true;

    // Knights
    if (attacks::knight_attacks(s) & pieces_bb(by_color, KNIGHT)) return true;

    // King
    if (attacks::king_attacks(s) & pieces_bb(by_color, KING)) return true;

    // Bishops / Queens
    Bitboard diag = pieces_bb(by_color, BISHOP) | pieces_bb(by_color, QUEEN);
    if (diag && (attacks::bishop_attacks(s, occ_all_) & diag)) return true;

    // Rooks / Queens
    Bitboard ortho = pieces_bb(by_color, ROOK) | pieces_bb(by_color, QUEEN);
    if (ortho && (attacks::rook_attacks(s, occ_all_) & ortho)) return true;

    return false;
}

bool Board::make_move(Move m) {
    StateInfo st;
    st.hash_key = hash_key_;
    st.castling = castling_;
    st.ep_square = ep_square_;
    st.halfmove_clock = halfmove_clock_;
    st.captured = NO_PIECE;

    Square from = m.from();
    Square to = m.to();
    Color us = side_;
    Color them = ~us;
    Piece moving = mailbox_[from];
    PieceType pt = piece_type(moving);

    // Clear previous ep hash
    if (ep_square_ != SQ_NONE) {
        if (legal_ep_available()) hash_key_ ^= zobrist::ep_file_keys[file_of(ep_square_)];
        ep_square_ = SQ_NONE;
    }

    // Update halfmove clock
    ++halfmove_clock_;
    if (pt == PAWN || m.is_capture()) {
        halfmove_clock_ = 0;
    }

    // Remove captured piece
    if (m.is_en_passant()) {
        Square cap_sq = (us == WHITE) ? static_cast<Square>(to - 8) : static_cast<Square>(to + 8);
        st.captured = mailbox_[cap_sq];
        remove_piece(cap_sq);
    } else if (m.is_capture()) {
        st.captured = mailbox_[to];
        remove_piece(to);
    }

    history_.push_back(st);

    // Move piece (and handle promotion)
    if (m.is_promotion()) {
        remove_piece(from);
        put_piece(make_piece(us, m.promotion_type()), to);
    } else {
        move_piece(from, to);
    }

    // Handle castling rook move
    if (m.flags() == MF_CASTLE_K) {
        if (us == WHITE) move_piece(SQ_H1, SQ_F1);
        else             move_piece(SQ_H8, SQ_F8);
    } else if (m.flags() == MF_CASTLE_Q) {
        if (us == WHITE) move_piece(SQ_A1, SQ_D1);
        else             move_piece(SQ_A8, SQ_D8);
    }

    // Set en passant square on double pawn push
    if (m.is_double_push()) {
        ep_square_ = (us == WHITE) ? static_cast<Square>(from + 8) : static_cast<Square>(from - 8);
    }

    // Update castling rights incrementally
    std::uint8_t new_castling = static_cast<std::uint8_t>(castling_ & CASTLING_UPDATE[from] & CASTLING_UPDATE[to]);
    if (new_castling != castling_) {
        hash_key_ ^= zobrist::castling_keys[castling_] ^ zobrist::castling_keys[new_castling];
        castling_ = new_castling;
    }

    // Flip side to move
    side_ = them;
    if (legal_ep_available()) hash_key_ ^= zobrist::ep_file_keys[file_of(ep_square_)];
    hash_key_ ^= zobrist::side_key;
    if (us == BLACK) ++fullmove_number_;

    // Legality check: did moving leave our king in check?
    if (in_check(us)) {
        unmake_move(m);
        return false;
    }

    return true;
}

void Board::unmake_move(Move m) {
    StateInfo st = history_.back();
    history_.pop_back();

    Color them = side_;
    Color us = ~them;
    side_ = us;
    if (us == BLACK) --fullmove_number_;

    Square from = m.from();
    Square to = m.to();

    // Reverse castling rook move
    if (m.flags() == MF_CASTLE_K) {
        if (us == WHITE) move_piece(SQ_F1, SQ_H1);
        else             move_piece(SQ_F8, SQ_H8);
    } else if (m.flags() == MF_CASTLE_Q) {
        if (us == WHITE) move_piece(SQ_D1, SQ_A1);
        else             move_piece(SQ_D8, SQ_A8);
    }

    // Reverse piece move (and promotion)
    if (m.is_promotion()) {
        remove_piece(to);
        put_piece(make_piece(us, PAWN), from);
    } else {
        move_piece(to, from);
    }

    // Restore captured piece
    if (st.captured != NO_PIECE) {
        if (m.is_en_passant()) {
            Square cap_sq = (us == WHITE) ? static_cast<Square>(to - 8) : static_cast<Square>(to + 8);
            put_piece(st.captured, cap_sq);
        } else {
            put_piece(st.captured, to);
        }
    }

    // Restore metadata directly
    hash_key_ = st.hash_key;
    castling_ = st.castling;
    ep_square_ = st.ep_square;
    halfmove_clock_ = st.halfmove_clock;
}

void Board::make_null_move() {
    StateInfo st;
    st.hash_key = hash_key_;
    st.castling = castling_;
    st.ep_square = ep_square_;
    st.halfmove_clock = halfmove_clock_;
    st.captured = NO_PIECE;
    history_.push_back(st);

    if (ep_square_ != SQ_NONE) {
        if (legal_ep_available()) hash_key_ ^= zobrist::ep_file_keys[file_of(ep_square_)];
        ep_square_ = SQ_NONE;
    }

    halfmove_clock_ = 0; // do not count a search-only pass toward a draw
    side_ = ~side_;
    hash_key_ ^= zobrist::side_key;
    if (side_ == WHITE) ++fullmove_number_;
}

void Board::unmake_null_move() {
    StateInfo st = history_.back();
    history_.pop_back();

    side_ = ~side_;
    if (side_ == BLACK) --fullmove_number_;

    hash_key_ = st.hash_key;
    castling_ = st.castling;
    ep_square_ = st.ep_square;
    halfmove_clock_ = st.halfmove_clock;
}

Move Board::parse_uci_move(const std::string& uci) const {
    MoveList moves;
    movegen::generate_legal(*this, moves);
    for (int i = 0; i < moves.count; ++i) {
        if (moves[i].to_uci() == uci) return moves[i];
    }
    return MOVE_NULL;
}

} // namespace rohu
