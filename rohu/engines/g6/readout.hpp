#include "../g5/g4.cpp"

// Frozen G4 trunk and dual readout. Preserve the global pool as well.
static void readout(const Features& f,const float* w,float* z,float* ctx){
        const float* a=w+28867;
        float scores[32][2]={};
        std::copy_n(f.pool,48,z);
        for(int i=0;i<f.n;i++)linear<48,2,false>(f.pieces[i],a,scores[i]);
        for(int j=0;j<2;j++){
            float mx=-1e30f,sum=0;
            for(int i=0;i<f.n;i++)mx=std::max(mx,scores[i][j]);
            for(int i=0;i<f.n;i++)sum+=scores[i][j]=std::exp(scores[i][j]-mx);
            for(int i=0;i<f.n;i++){
                float coeff=scores[i][j]/sum;
                for(int k=0;k<48;k++)z[48+48*j+k]+=coeff*f.pieces[i][k];
            }
        }
        float h[96],values[4];
        a+=98;
        linear<144,96>(z,a,h);a+=145*96;
        linear<144,36,false>(z,a,ctx);a+=145*36;
        for(int j=0;j<4;j++){
            float v=a[96+j];
            for(int k=24*j;k<24*(j+1);k++)v+=a[k]*h[k];
            values[j]=std::tanh(v);z[144]+=values[j]*.25f;
        }

}
API int embedding(const char* fen,const float* w,float* z){
    Board b;
    if(!b.set_fen(fen)||popcount(b.occupancy_all())>32)return 0;
    Features f;
    MoveList l;
    movegen::generate_legal(b,l);
    Graph graph(b);
    encode(b,l,w,f,graph,true);
    float ctx[36];
    std::fill_n(z,145,0.f);
    readout(f,w,z,ctx);
    return 1;
}
