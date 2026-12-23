#include "attacks.hpp"
#include "board.hpp"
#include "fragility.hpp"
#include "movegen.hpp"
#include <chrono>
#include <iostream>
#include <random>
#include <vector>

using namespace rohu;
using namespace rohu::fragility;
bool same(const PivotInfo& a, const PivotInfo& b) {
    return a.sq == b.sq && a.piece == b.piece && a.centrality == b.centrality && a.attacked == b.attacked;
}
bool same(const FragilityReport& a, const FragilityReport& b) {
    return a.total == b.total && a.delta == b.delta && a.f_us == b.f_us && a.f_them == b.f_them
        && a.node_count == b.node_count && a.edge_count == b.edge_count && a.tactical == b.tactical
        && same(a.pivot_us,b.pivot_us) && same(a.pivot_them,b.pivot_them);
}
int main() {
    zobrist::init();
    attacks::init();
    std::mt19937 rng(808);
    std::vector<Board> roots;
    for (auto fen : {"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1",
                     "4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1",
                     "1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1"}) {
        Board b;
        b.set_fen(fen);
        roots.push_back(b);
    }
    for (int game=0;game<12;++game) {
        Board b;
        for (int ply=0;ply<80;++ply) {
            MoveList legal;
            movegen::generate_legal(b,legal);
            if (!legal.count) break;
            roots.push_back(b);
            b.make_move(legal[rng()%legal.count]);
        }
    }
    long long count=0, hits=0, sources=0;
    double ms[2]{};
    volatile double checksum=0;
    for (auto& b : roots) {
        auto side=b.side_to_move();
        GraphCache cache;
        analyze(b,side,&cache,nullptr,true);
        MoveList legal;
        movegen::generate_legal(b,legal);
        for (int i=0;i<legal.count;++i) {
            b.make_move(legal[i]);
            auto a=analyze(b,side,nullptr,nullptr,true);
            auto c=analyze(b,side,nullptr,&cache,true);
            if (!same(a,c)) { std::cerr << "Mismatch " << b.to_fen(); return 1; }
            ++count;
            hits+=c.reused_sources;
            sources+=c.node_count;
            b.unmake_move(legal[i]);
        }
        // Alternate order and include the root snapshot cost in each batch.
        for (int step=0;step<4;++step) {
            bool inc=step==1 || step==2;
            auto start=std::chrono::steady_clock::now();
            checksum+=analyze(b,side,inc?&cache:nullptr,nullptr,true).delta;
            for (int i=0;i<legal.count;++i) {
                b.make_move(legal[i]);
                checksum+=analyze(b,side,nullptr,inc?&cache:nullptr,true).delta;
                b.unmake_move(legal[i]);
            }
            ms[inc]+=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();
        }
    }
    std::cout << "roots=" << roots.size() << " children=" << count << " identical; reused=" << hits
              << "/" << sources << " full_ms=" << ms[0] << " incremental_ms=" << ms[1]
              << " speedup=" << ms[0]/ms[1] << "\n";
}
