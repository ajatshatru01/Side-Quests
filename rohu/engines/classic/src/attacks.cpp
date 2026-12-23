#include "attacks.hpp"

#include <cstring>
#include <vector>

namespace rohu {
namespace attacks {

namespace {

struct Magic {
    Bitboard* table = nullptr;
    Bitboard mask   = 0;
    Bitboard magic  = 0;
    int shift       = 0;

    inline std::size_t index(Bitboard occ) const {
        return static_cast<std::size_t>(((occ & mask) * magic) >> shift);
    }
};

Bitboard g_pawn_attacks[COLOR_NB][SQUARE_NB];
Bitboard g_knight_attacks[SQUARE_NB];
Bitboard g_king_attacks[SQUARE_NB];

Magic g_bishop_magics[SQUARE_NB];
Magic g_rook_magics[SQUARE_NB];

// Total plain magic table storage:
//   Bishops: 5,248 entries (~41 KB)
//   Rooks:   102,400 entries (~800 KB)
//   Total:   < 850 KB — fits well inside the 10 MB RAM budget.
Bitboard g_bishop_table[5248];
Bitboard g_rook_table[102400];

// Deterministic PRNG (xorshift64*) for reproducible magic generation
std::uint64_t g_rng_state = 0x9E3779B97F4A7C15ULL;

std::uint64_t next_rand() {
    std::uint64_t x = g_rng_state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    g_rng_state = x;
    return x * 0x2545F4914F6CDD1DULL;
}

std::uint64_t sparse_rand() {
    return next_rand() & next_rand() & next_rand();
}

Bitboard bishop_mask(Square s) {
    Bitboard mask = 0;
    int r0 = rank_of(s), f0 = file_of(s);
    for (int r = r0 + 1, f = f0 + 1; r < 7 && f < 7; ++r, ++f) mask |= square_bb(make_square(f, r));
    for (int r = r0 + 1, f = f0 - 1; r < 7 && f > 0; ++r, --f) mask |= square_bb(make_square(f, r));
    for (int r = r0 - 1, f = f0 + 1; r > 0 && f < 7; --r, ++f) mask |= square_bb(make_square(f, r));
    for (int r = r0 - 1, f = f0 - 1; r > 0 && f > 0; --r, --f) mask |= square_bb(make_square(f, r));
    return mask;
}

Bitboard rook_mask(Square s) {
    Bitboard mask = 0;
    int r0 = rank_of(s), f0 = file_of(s);
    for (int r = r0 + 1; r < 7; ++r) mask |= square_bb(make_square(f0, r));
    for (int r = r0 - 1; r > 0; --r) mask |= square_bb(make_square(f0, r));
    for (int f = f0 + 1; f < 7; ++f) mask |= square_bb(make_square(f, r0));
    for (int f = f0 - 1; f > 0; --f) mask |= square_bb(make_square(f, r0));
    return mask;
}

Bitboard bishop_attacks_slow(Square s, Bitboard occ) {
    Bitboard atk = 0;
    int r0 = rank_of(s), f0 = file_of(s);
    const int dr[4] = { 1,  1, -1, -1};
    const int df[4] = { 1, -1,  1, -1};
    for (int d = 0; d < 4; ++d) {
        int r = r0 + dr[d], f = f0 + df[d];
        while (r >= 0 && r < 8 && f >= 0 && f < 8) {
            Square t = make_square(f, r);
            atk |= square_bb(t);
            if (occ & square_bb(t)) break;
            r += dr[d];
            f += df[d];
        }
    }
    return atk;
}

Bitboard rook_attacks_slow(Square s, Bitboard occ) {
    Bitboard atk = 0;
    int r0 = rank_of(s), f0 = file_of(s);
    const int dr[4] = { 1, -1,  0,  0};
    const int df[4] = { 0,  0,  1, -1};
    for (int d = 0; d < 4; ++d) {
        int r = r0 + dr[d], f = f0 + df[d];
        while (r >= 0 && r < 8 && f >= 0 && f < 8) {
            Square t = make_square(f, r);
            atk |= square_bb(t);
            if (occ & square_bb(t)) break;
            r += dr[d];
            f += df[d];
        }
    }
    return atk;
}

void init_leapers() {
    for (int sq = 0; sq < SQUARE_NB; ++sq) {
        Square s = static_cast<Square>(sq);
        Bitboard b = square_bb(s);

        // Pawns
        g_pawn_attacks[WHITE][sq] = ((b << 7) & ~FILE_H_BB) | ((b << 9) & ~FILE_A_BB);
        g_pawn_attacks[BLACK][sq] = ((b >> 9) & ~FILE_H_BB) | ((b >> 7) & ~FILE_A_BB);

        // Knights
        Bitboard n = 0;
        n |= (b << 17) & ~FILE_A_BB;
        n |= (b << 15) & ~FILE_H_BB;
        n |= (b << 10) & ~(FILE_A_BB | FILE_B_BB);
        n |= (b << 6)  & ~(FILE_G_BB | FILE_H_BB);
        n |= (b >> 17) & ~FILE_H_BB;
        n |= (b >> 15) & ~FILE_A_BB;
        n |= (b >> 10) & ~(FILE_G_BB | FILE_H_BB);
        n |= (b >> 6)  & ~(FILE_A_BB | FILE_B_BB);
        g_knight_attacks[sq] = n;

        // King
        Bitboard k = 0;
        k |= (b << 8) | (b >> 8);
        k |= (b << 1) & ~FILE_A_BB;
        k |= (b >> 1) & ~FILE_H_BB;
        k |= (b << 9) & ~FILE_A_BB;
        k |= (b << 7) & ~FILE_H_BB;
        k |= (b >> 7) & ~FILE_A_BB;
        k |= (b >> 9) & ~FILE_H_BB;
        g_king_attacks[sq] = k;
    }
}

void init_magics(bool is_rook, Magic magics[SQUARE_NB], Bitboard* table_base) {
    Bitboard* cursor = table_base;
    Bitboard occs[4096];
    Bitboard ref[4096];
    std::uint32_t epoch[4096] = {};
    std::uint32_t cur_epoch = 0;

    for (int sq = 0; sq < SQUARE_NB; ++sq) {
        Square s = static_cast<Square>(sq);
        Magic& m = magics[sq];
        m.mask = is_rook ? rook_mask(s) : bishop_mask(s);
        int bits = popcount(m.mask);
        int size = 1 << bits;
        m.shift = 64 - bits;
        m.table = cursor;
        cursor += size;

        // Enumerate all subsets of m.mask via Carry-Rippler trick
        int count = 0;
        Bitboard b = 0;
        do {
            occs[count] = b;
            ref[count] = is_rook ? rook_attacks_slow(s, b) : bishop_attacks_slow(s, b);
            ++count;
            b = (b - m.mask) & m.mask;
        } while (b != 0);

        // Find a collision-free (or constructive-collision) magic number
        for (;;) {
            Bitboard candidate = sparse_rand();
            if (popcount((m.mask * candidate) & 0xFF00000000000000ULL) < 6) continue;

            ++cur_epoch;
            bool fail = false;
            for (int i = 0; i < count; ++i) {
                std::size_t idx = static_cast<std::size_t>(((occs[i] & m.mask) * candidate) >> m.shift);
                if (epoch[idx] < cur_epoch) {
                    epoch[idx] = cur_epoch;
                    m.table[idx] = ref[i];
                } else if (m.table[idx] != ref[i]) {
                    fail = true;
                    break;
                }
            }
            if (!fail) {
                m.magic = candidate;
                break;
            }
        }
    }
}

bool g_initialized = false;

} // namespace

void init() {
    if (g_initialized) return;
    g_rng_state = 0x9E3779B97F4A7C15ULL;
    init_leapers();
    init_magics(false, g_bishop_magics, g_bishop_table);
    init_magics(true,  g_rook_magics,   g_rook_table);
    g_initialized = true;
}

Bitboard pawn_attacks(Color c, Square s) {
    return g_pawn_attacks[c][s];
}

Bitboard knight_attacks(Square s) {
    return g_knight_attacks[s];
}

Bitboard king_attacks(Square s) {
    return g_king_attacks[s];
}

Bitboard bishop_attacks(Square s, Bitboard occ) {
    const Magic& m = g_bishop_magics[s];
    return m.table[m.index(occ)];
}

Bitboard rook_attacks(Square s, Bitboard occ) {
    const Magic& m = g_rook_magics[s];
    return m.table[m.index(occ)];
}

Bitboard queen_attacks(Square s, Bitboard occ) {
    return bishop_attacks(s, occ) | rook_attacks(s, occ);
}

} // namespace attacks
} // namespace rohu
