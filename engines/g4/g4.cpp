#include "graph.hpp"
// Single-position CPU inference. Inputs and packed parameters are row-major.
template<int I,int O,bool relu=true>
inline void linear(const float* x,const float* w,float* __restrict y) {
    for(int j=0;j<O;j++) y[j]=w[I*O+j];
    for(int i=0;i<I;i++) if(x[i]!=0)
        for(int j=0;j<O;j++) y[j]+=x[i]*w[i*O+j];
    if(relu) for(int j=0;j<O;j++) y[j]=y[j]>0 ? y[j]:0;
}

struct Features{
    float pieces[32][48]={},pool[48]={},moves[256][36]={};
    int n=0;
};
void encode(const Board& b,const MoveList& list,const float* w,Features& f,const Graph& g,bool attention){
    const auto* table=w+48205;
    int type[64]={};
    float norm[64]={};
    for(int i=0;i<64;i++)while(!g.x[i][type[i]])type[i]++;
    auto weight=[&](int c,int i,int j){return table[(c*13+type[i])*13+type[j]];};
    if(attention)for(int i=0;i<64;i++){
        float total=0;int count=0;
        for(int c=0;c<4;c++){
            auto src=g.in[c][i];
            while(src){total+=weight(c,i,pop_lsb(src));count++;}
        }
        if(count)norm[i]=count/total;
    }
    constexpr int D=48;
    alignas(32) float h[64][D],next[64][D];
    for(int i=0;i<64;i++) linear<22,D>(g.x[i],w,h[i]);
    w+=23*D;
    for(int layer=0;layer<2;layer++){
        for(int i=0;i<64;i++){
            float z[5*D]={};
            std::copy_n(h[i],D,z);
            for(int c=0;c<4;c++){
                auto src=g.in[c][i];
                while(src){
                    auto j=pop_lsb(src);
                    float a=attention?weight(c,i,j)*norm[i]:1.f;
                    for(int k=0;k<D;k++)z[(c+1)*D+k]+=a*h[j][k];
                }
            }
            linear<5*D,D>(z,w,next[i]);
        }
        for(int i=0;i<64;i++)for(int k=0;k<D;k++)h[i][k]+=next[i][k];
        w+=(5*D+1)*D;
    }
    for(int i=0;i<64;i++){
        for(int k=0;k<D;k++)f.pool[k]+=h[i][k]*.125f;
        if(b.piece_on(Square(i)))std::copy_n(h[i],48,f.pieces[f.n++]);
    }
    for(int i=0;i<list.count;i++){
        auto m=list[i];
        float u[104]={};
        std::copy_n(h[m.from()],48,u);std::copy_n(h[m.to()],48,u+48);
        u[96+m.promotion_type()]=1;u[102]=m.is_capture();u[103]=m.is_castle();
        auto p=f.moves[i];
        linear<104,32>(u,w,p);
        linear<32,2,false>(p,w+105*32,p+32);
        p[34]=m.is_capture();p[35]=m.is_promotion();
    }
}
