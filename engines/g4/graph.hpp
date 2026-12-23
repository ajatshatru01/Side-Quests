#pragma once
#include "board.hpp"
#include "movegen.hpp"
#include "attacks.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <vector>
#include <chrono>
using namespace rohu;
#define API extern "C" __declspec(dllexport)
API void init3(){zobrist::init();attacks::init();}
struct Graph {
    float x[64][22]={};
    Bitboard in[4][64]={};
    Graph(const Board& b){
        auto occ=b.occupancy_all();
        auto us=b.side_to_move();
        bool check=b.in_check();
        for(int i=0;i<64;i++){
            Square s=Square(i);
            int f=file_of(s),r=rank_of(s);
            auto p=b.piece_on(s);
            auto c=piece_color(p);
            float* t=x[i];
            t[p==NO_PIECE?12:int(piece_type(p))-1+6*(c!=us)]=1;
            t[13]=f/7.f;t[14]=std::min(f,7-f)/3.f;
            t[15]=(us==WHITE?r:7-r)/7.f;t[16]=std::min(r,7-r)/3.f;
            t[17]=b.ep_square()==s;t[21]=check;
            if(!p)continue;
            t[18+(c!=us)]=1;
            t[20]=!!(b.castling_rights()&(i==0?2:i==7?1:i==56?8:i==63?4:0));
            auto pt=piece_type(p);
            auto rays=[&](Bitboard o){
                switch(pt){
                    case PAWN:return attacks::pawn_attacks(c,s);
                    case KNIGHT:return attacks::knight_attacks(s);
                    case BISHOP:return attacks::bishop_attacks(s,o);
                    case ROOK:return attacks::rook_attacks(s,o);
                    case QUEEN:return attacks::queen_attacks(s,o);
                    default:return attacks::king_attacks(s);
                }
            };
            Bitboard edges=rays(occ),bit=square_bb(s);
            Square king=b.king_square(c);
            if(s!=king){
                for(int diag=0;diag<2;diag++){
                    auto ray=[&](Square q,Bitboard o){return diag?attacks::bishop_attacks(q,o):attacks::rook_attacks(q,o);};
                    auto near=ray(king,occ);
                    if(!(near&bit))continue;
                    auto enemy=b.pieces_bb(~c,diag?BISHOP:ROOK)|b.pieces_bb(~c,QUEEN);
                    auto sniper=enemy&ray(king,occ^bit)&~near;
                    if(!sniper)continue;
                    // Only the line through the king and the pinned square.
                    Bitboard allowed=0;
                    int df=file_of(s)-file_of(king),dr=rank_of(s)-rank_of(king);
                    for(int q=0;q<64;q++)if((q%8-file_of(king))*dr==(q/8-rank_of(king))*df)allowed|=1ULL<<q;
                    edges&=allowed;
                    in[2][king]|=bit;in[2][s]|=square_bb(king);
                }
            }
            if(pt==BISHOP||pt==ROOK||pt==QUEEN){
                auto beyond=rays(occ&~(edges&occ))&~rays(occ);
                while(beyond)in[3][pop_lsb(beyond)]|=bit;
            }
            while(edges){
                auto dest=pop_lsb(edges);
                in[!!(b.occupancy(c)&square_bb(dest))][dest]|=bit;
            }
        }
    }
};
