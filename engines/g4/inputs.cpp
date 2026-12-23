#include "graph.hpp"
API int inputs(const char* fen,float* x,unsigned short* pairs,unsigned char* moves) {
    Board b;
    if(!b.set_fen(fen)||popcount(b.occupancy_all())>32)return -1;
    Graph g(b);
    std::memcpy(x,g.x,sizeof(g.x));
    int type[64];
    for(int i=0;i<64;i++){
        int j=0;while(!g.x[i][j])j++;
        type[i]=j;
    }
    int n=0;
    for(int c=0;c<4;c++)for(int i=0;i<64;i++){
        auto a=g.in[c][i];
        while(a){
            int j=pop_lsb(a);
            pairs[2*n]=4096*c+64*i+j;
            pairs[2*n+1]=(c*13+type[i])*13+type[j];
            n++;
        }
    }
    MoveList l;movegen::generate_legal(b,l);
    for(auto m:l){
        *moves++=m.from();*moves++=m.to();*moves++=m.promotion_type();
        *moves++=m.is_capture();*moves++=m.is_castle();
    }
    return n*256+l.count;
}
