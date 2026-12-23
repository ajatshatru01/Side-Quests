#pragma once
#include "summary.hpp"
// Least valuable legal recapture, recomputing x-rays and pins at each exchange.
constexpr int cost[]={0,100,320,330,500,900,20000};
inline int captured(const Board& b,Move m){
    int gain=m.is_en_passant()?100:cost[piece_type(b.piece_on(m.to()))];
    if(m.is_promotion())gain+=cost[m.promotion_type()]-100;
    return gain;
}
int recapture(Board& b,Square t,const Graph& g,bool incremental){
    auto attackers=g.in[0][t]&b.occupancy(b.side_to_move());
    if(!attackers||piece_type(b.piece_on(t))==KING)return 0;
    for(int pt=PAWN;pt<=KING;pt++){
        auto available=attackers&b.pieces_bb(b.side_to_move(),PieceType(pt));
        while(available){
            Square src=pop_lsb(available);
            bool promo=pt==PAWN&&(rank_of(t)==0||rank_of(t)==7);
            Move m(src,t,promo?MF_PROMO_CAP_Q:MF_CAPTURE);
            int gain=captured(b,m);
            if(!b.make_move(m))continue;
            Graph next(b,incremental?&g:nullptr,m);
            int score=gain-recapture(b,t,next,incremental);
            b.unmake_move(m);
            return std::max(0,score);
        }
    }
    return 0;
}
int see(Board& b,Move m,const Graph& g,bool incremental){
    int score=captured(b,m);
    if(!b.make_move(m))return -20000;
    Graph after(b,incremental?&g:nullptr,m);
    score-=recapture(b,m.to(),after,incremental);
    b.unmake_move(m);
    return score;
}
API int exchange(const char* fen,const char* uci){
    Board b;
    if(!b.set_fen(fen))return -30000;
    auto m=b.parse_uci_move(uci);
    if(m.is_null())return -30000;
    Graph g(b);
    return see(b,m,g,true);
}
API int verify_delta(const char* fen,const char* uci){
    Board b;
    if(!b.set_fen(fen))return -1;
    Graph g(b);
    auto m=b.parse_uci_move(uci);
    if(m.is_null()||!b.make_move(m))return -2;
    Graph inc(b,&g,m),full(b);
    return std::memcmp(inc.in,full.in,sizeof(inc.in))==0&&std::memcmp(inc.x,full.x,sizeof(inc.x))==0;
}
