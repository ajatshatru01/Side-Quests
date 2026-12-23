#include "see.hpp"
#include "g4.cpp"
constexpr int BLOCK=769*64+65*32+33;
float predict(const float* x,const float* w){
    float h[64],p[32],v;
    linear<768,64>(x,w,h);
    linear<64,32>(h,w+769*64,p);
    linear<32,1,false>(p,w+769*64+65*32,&v);
    return v;
}
API void side_outputs(const char* fen,const float* w,float* out){
    float x[WIDTH];
    if(!describe(fen,x))return;
    out[0]=std::tanh(predict(x,w));out[1]=std::tanh(predict(x,w+BLOCK));
    out[2]=1/(1+std::exp(-predict(x,w+2*BLOCK)));
}
