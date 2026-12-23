#include "graph.hpp"
// Time graph construction alone. Board move generation and parent setup
// are outside the timed interval. Read the complete relation matrix.
API double measure(const char* fen,int inc,int loops,unsigned long long* fingerprint){
    Board b;
    if(!b.set_fen(fen))return -1;
    Graph base(b);
    MoveList legal;
    movegen::generate_legal(b,legal);
    if(!legal.count)return 0;
    std::vector<Board> boards;
    for(auto m:legal){
        b.make_move(m);
        boards.push_back(b);
        b.unmake_move(m);
    }
    auto start=std::chrono::steady_clock::now();
    unsigned long long sum=0;
    for(int r=0;r<loops;r++)for(int i=0;i<legal.count;i++){
        Graph g(boards[i],inc?&base:nullptr,legal[i]);
        for(int c=0;c<4;c++)for(int j=0;j<64;j++)sum+=g.in[c][j];
        for(int j=0;j<64;j++)sum+=g.x[j][12]+g.x[j][17]+g.x[j][21];
    }
    auto end=std::chrono::steady_clock::now();
    *fingerprint=sum;
    return std::chrono::duration<double,std::nano>(end-start).count()/(loops*legal.count);
}
