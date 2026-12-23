#pragma once

#include <cstdint>
#include <string>
#include <array>

namespace rohu {

using Bitboard = std::uint64_t;
using Key = std::uint64_t;

enum Color : int {
    WHITE = 0,
    BLACK = 1,
    COLOR_NB = 2
};

constexpr Color operator~(Color c) {
    return static_cast<Color>(c ^ 1);
}

enum PieceType : int {
    NO_PIECE_TYPE = 0,
    PAWN = 1,
    KNIGHT = 2,
    BISHOP = 3,
    ROOK = 4,
    QUEEN = 5,
    KING = 6,
    PIECE_TYPE_NB = 7
};

enum Piece : int {
    NO_PIECE = 0,
    W_PAWN = 1, W_KNIGHT = 2, W_BISHOP = 3, W_ROOK = 4, W_QUEEN = 5, W_KING = 6,
    B_PAWN = 9, B_KNIGHT = 10, B_BISHOP = 11, B_ROOK = 12, B_QUEEN = 13, B_KING = 14,
    PIECE_NB = 16
};

constexpr Piece make_piece(Color c, PieceType pt) {
    return static_cast<Piece>((c << 3) | pt);
}

constexpr PieceType piece_type(Piece p) {
    return static_cast<PieceType>(p & 7);
}

constexpr Color piece_color(Piece p) {
    return static_cast<Color>((p >> 3) & 1);
}

// 12-index mapping for compact piece bitboards: 0..5 White P..K, 6..11 Black P..K
constexpr int piece_to_bb_index(Piece p) {
    return (piece_color(p) == WHITE ? 0 : 6) + (static_cast<int>(piece_type(p)) - 1);
}

constexpr Piece bb_index_to_piece(int idx) {
    return idx < 6 ? make_piece(WHITE, static_cast<PieceType>(idx + 1))
                   : make_piece(BLACK, static_cast<PieceType>(idx - 5));
}

enum Square : int {
    SQ_A1 = 0, SQ_B1, SQ_C1, SQ_D1, SQ_E1, SQ_F1, SQ_G1, SQ_H1,
    SQ_A2, SQ_B2, SQ_C2, SQ_D2, SQ_E2, SQ_F2, SQ_G2, SQ_H2,
    SQ_A3, SQ_B3, SQ_C3, SQ_D3, SQ_E3, SQ_F3, SQ_G3, SQ_H3,
    SQ_A4, SQ_B4, SQ_C4, SQ_D4, SQ_E4, SQ_F4, SQ_G4, SQ_H4,
    SQ_A5, SQ_B5, SQ_C5, SQ_D5, SQ_E5, SQ_F5, SQ_G5, SQ_H5,
    SQ_A6, SQ_B6, SQ_C6, SQ_D6, SQ_E6, SQ_F6, SQ_G6, SQ_H6,
    SQ_A7, SQ_B7, SQ_C7, SQ_D7, SQ_E7, SQ_F7, SQ_G7, SQ_H7,
    SQ_A8, SQ_B8, SQ_C8, SQ_D8, SQ_E8, SQ_F8, SQ_G8, SQ_H8,
    SQ_NONE = 64,
    SQUARE_NB = 64
};

constexpr int file_of(Square s) { return static_cast<int>(s) & 7; }
constexpr int rank_of(Square s) { return static_cast<int>(s) >> 3; }
constexpr Square make_square(int file, int rank) {
    return static_cast<Square>((rank << 3) | file);
}
constexpr Bitboard square_bb(Square s) { return Bitboard(1) << s; }

inline std::string square_to_string(Square s) {
    if (s == SQ_NONE) return "-";
    std::string str(2, ' ');
    str[0] = static_cast<char>('a' + file_of(s));
    str[1] = static_cast<char>('1' + rank_of(s));
    return str;
}

inline Square string_to_square(const std::string& str) {
    if (str.size() < 2) return SQ_NONE;
    int f = str[0] - 'a';
    int r = str[1] - '1';
    if (f < 0 || f > 7 || r < 0 || r > 7) return SQ_NONE;
    return make_square(f, r);
}

inline char piece_to_char(Piece p) {
    switch (p) {
        case W_PAWN:   return 'P';
        case W_KNIGHT: return 'N';
        case W_BISHOP: return 'B';
        case W_ROOK:   return 'R';
        case W_QUEEN:  return 'Q';
        case W_KING:   return 'K';
        case B_PAWN:   return 'p';
        case B_KNIGHT: return 'n';
        case B_BISHOP: return 'b';
        case B_ROOK:   return 'r';
        case B_QUEEN:  return 'q';
        case B_KING:   return 'k';
        default:       return '.';
    }
}

inline Piece char_to_piece(char ch) {
    switch (ch) {
        case 'P': return W_PAWN;
        case 'N': return W_KNIGHT;
        case 'B': return W_BISHOP;
        case 'R': return W_ROOK;
        case 'Q': return W_QUEEN;
        case 'K': return W_KING;
        case 'p': return B_PAWN;
        case 'n': return B_KNIGHT;
        case 'b': return B_BISHOP;
        case 'r': return B_ROOK;
        case 'q': return B_QUEEN;
        case 'k': return B_KING;
        default:  return NO_PIECE;
    }
}

// File and rank masks
constexpr Bitboard FILE_A_BB = 0x0101010101010101ULL;
constexpr Bitboard FILE_B_BB = FILE_A_BB << 1;
constexpr Bitboard FILE_C_BB = FILE_A_BB << 2;
constexpr Bitboard FILE_D_BB = FILE_A_BB << 3;
constexpr Bitboard FILE_E_BB = FILE_A_BB << 4;
constexpr Bitboard FILE_F_BB = FILE_A_BB << 5;
constexpr Bitboard FILE_G_BB = FILE_A_BB << 6;
constexpr Bitboard FILE_H_BB = FILE_A_BB << 7;

constexpr Bitboard RANK_1_BB = 0x00000000000000FFULL;
constexpr Bitboard RANK_2_BB = RANK_1_BB << 8;
constexpr Bitboard RANK_3_BB = RANK_1_BB << 16;
constexpr Bitboard RANK_4_BB = RANK_1_BB << 24;
constexpr Bitboard RANK_5_BB = RANK_1_BB << 32;
constexpr Bitboard RANK_6_BB = RANK_1_BB << 40;
constexpr Bitboard RANK_7_BB = RANK_1_BB << 48;
constexpr Bitboard RANK_8_BB = RANK_1_BB << 56;

// Bit manipulation helpers (portable GCC/Clang/MinGW)
inline int popcount(Bitboard b) {
    return __builtin_popcountll(b);
}

inline Square lsb(Bitboard b) {
    return static_cast<Square>(__builtin_ctzll(b));
}

inline Square pop_lsb(Bitboard& b) {
    Square s = lsb(b);
    b &= b - 1;
    return s;
}

// Castling rights bitmask
enum CastlingRights : std::uint8_t {
    NO_CASTLING = 0,
    WHITE_OO    = 1,
    WHITE_OOO   = 2,
    BLACK_OO    = 4,
    BLACK_OOO   = 8,
    ALL_CASTLING = WHITE_OO | WHITE_OOO | BLACK_OO | BLACK_OOO
};

// Move encoding (32-bit compact, easy to inspect):
// bits  0..5 : from square (6 bits)
// bits  6..11: to square (6 bits)
// bits 12..15: move flags (4 bits)
enum MoveFlags : std::uint32_t {
    MF_QUIET      = 0,
    MF_DOUBLE_PUSH= 1,
    MF_CASTLE_K   = 2,
    MF_CASTLE_Q   = 3,
    MF_CAPTURE    = 4,
    MF_EN_PASSANT = 5,
    MF_PROMO_N    = 8,
    MF_PROMO_B    = 9,
    MF_PROMO_R    = 10,
    MF_PROMO_Q    = 11,
    MF_PROMO_CAP_N= 12,
    MF_PROMO_CAP_B= 13,
    MF_PROMO_CAP_R= 14,
    MF_PROMO_CAP_Q= 15
};

class Move {
public:
    constexpr Move() : data_(0) {}
    constexpr explicit Move(std::uint32_t raw) : data_(raw) {}
    constexpr Move(Square from, Square to, MoveFlags flags = MF_QUIET)
        : data_(static_cast<std::uint32_t>(from)
                | (static_cast<std::uint32_t>(to) << 6)
                | (static_cast<std::uint32_t>(flags) << 12)) {}

    constexpr Square from() const { return static_cast<Square>(data_ & 0x3F); }
    constexpr Square to() const { return static_cast<Square>((data_ >> 6) & 0x3F); }
    constexpr MoveFlags flags() const { return static_cast<MoveFlags>((data_ >> 12) & 0xF); }

    constexpr bool is_null() const { return data_ == 0; }
    constexpr bool is_capture() const { return (flags() & MF_CAPTURE) != 0; }
    constexpr bool is_promotion() const { return (flags() & 8) != 0; }
    constexpr bool is_en_passant() const { return flags() == MF_EN_PASSANT; }
    constexpr bool is_castle() const { return flags() == MF_CASTLE_K || flags() == MF_CASTLE_Q; }
    constexpr bool is_double_push() const { return flags() == MF_DOUBLE_PUSH; }

    constexpr PieceType promotion_type() const {
        return is_promotion()
            ? static_cast<PieceType>((flags() & 3) + KNIGHT)
            : NO_PIECE_TYPE;
    }

    constexpr std::uint32_t raw() const { return data_; }
    constexpr bool operator==(const Move& o) const { return data_ == o.data_; }
    constexpr bool operator!=(const Move& o) const { return data_ != o.data_; }

    std::string to_uci() const {
        if (is_null()) return "0000";
        std::string s = square_to_string(from()) + square_to_string(to());
        if (is_promotion()) {
            switch (promotion_type()) {
                case KNIGHT: s += 'n'; break;
                case BISHOP: s += 'b'; break;
                case ROOK:   s += 'r'; break;
                case QUEEN:  s += 'q'; break;
                default: break;
            }
        }
        return s;
    }

private:
    std::uint32_t data_;
};

constexpr Move MOVE_NULL = Move(0);

constexpr int MAX_MOVES = 256;
constexpr int MAX_PLY   = 128;

constexpr const char* STARTPOS_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

} // namespace rohu
