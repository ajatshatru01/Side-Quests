#pragma once
#include "graph.hpp"
// Graph-level features shared between independently fitted models.
constexpr int WIDTH=768;
void summarize(const Graph& g,float* out){
    int types[64]={};
    std::fill_n(out,WIDTH,0.f);
    for(int i=0;i<64;i++)while(g.x[i][types[i]]==0)types[i]++;
    for(int i=0;i<64;i++){
        int t=types[i];
        for(int c=0;c<4;c++){
            auto src=g.in[c][i];
            while(src){
                int j=pop_lsb(src);
                out[(c*13+t)*13+types[j]]+=t==12?.125f:1.f;
            }
        }
        if(t==12)continue;
        auto p=out+676+7*t;
        p[0]++;p[1]+=g.x[i][14];p[2]+=g.x[i][15];
        p[3]+=g.in[0][i]&&!g.in[1][i];
        p[4]+=!!g.in[1][i];p[5]+=popcount(g.in[0][i])>popcount(g.in[1][i]);
        p[6]+=!!g.in[2][i];
    }
    out[760]=g.x[0][21];
}
API int describe(const char* fen,float* output){
    Board b;
    if(!b.set_fen(fen))return 0;
    Graph g(b);summarize(g,output);return 1;
}
