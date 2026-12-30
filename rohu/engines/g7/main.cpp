// Native G7. Share G6's frozen graph encoder, root policy and alpha-beta search.
#include "../g6/search.cpp"
#include "../g6/joint_uci.hpp"
#include "uci.hpp"
#include <iostream>
#include <iomanip>

namespace joint {
#include "../g6/cache/joint_weights.hpp"
#include "voc.hpp"
static Config cfg{Hybrid,0,96,0,0,-1,defaultOrder,1650,250,defaultEntropy,defaultGain,defaultRisk,2000,1000};
static int cap=500, strength=300, diagnostics=0;
#ifdef ROHU_G8
// Study 04 elapsed-time pilot. G7 builds do not expose this control.
static int stopMode=1, stopScale=1161, trace=0;
#endif
#ifdef ROHU_STUDY02
static int baseScale=1000;
#endif
struct Option { const char* name; int* value; int lo,hi; };
static Option options[] = {
#ifdef ROHU_G8
    {"LearnedStop",&stopMode,0,1}, {"StopScale",&stopScale,400,1800}, {"TraceSteps",&trace,0,1},
#endif
#ifdef ROHU_STUDY02
    {"BaseScale",&baseScale,500,2000},
#endif
    {"MaxMoveTime",&cap,0,600000}, {"VoCStrength",&strength,0,700},
    {"Order",&cfg.order,0,50000}, {"Diagnostics",&diagnostics,0,1}
};
void identify(){
#ifdef ROHU_G8
    std::cout<<"id name Rohu G8 Experimental\nid author Rohu Project\n";
#else
    std::cout<<"id name Rohu G7\nid author Rohu Project\n";
#endif
    for(const auto& o:options)
        std::cout<<"option name "<<o.name<<" type spin default "<<*o.value<<" min "<<o.lo<<" max "<<o.hi<<"\n";
}
bool configure(const std::string& name,int value){
    for(auto& o:options)if(name==o.name){
        *o.value=std::clamp(value,o.lo,o.hi);
        return true;
    }
    return false;
}

void play(Board& b,SearchLimits limits){
    using I=std::int64_t;
    if(popcount(b.occupancy_all())>32 || !b.pieces_bb(WHITE,KING) || !b.pieces_bb(BLACK,KING)){
        search::write_line("bestmove 0000");
        return;
    }
    bool clock=!limits.infinite && limits.movetime_ms<0 && limits.time_left_ms>=0;
    bool bare=!limits.infinite && limits.movetime_ms<0 && limits.time_left_ms<0 &&
              !limits.max_nodes && limits.max_depth==MAX_PLY-1;
    MoveList legal;
    movegen::generate_legal(b,legal);
    if((clock||bare) && legal.count==1){
        search::write_line("bestmove "+legal[0].to_uci());
        return;
    }
    Node root;
    if(legal.count && !b.is_repetition() && b.halfmove_clock()<100 && !b.insufficient_material())
        Model{weights,cfg}.eval(root,b,legal,nullptr,MOVE_NULL);
    int order[4096]={},captures=0;
    for(const auto& edge:root.edges){
        order[edge.move.from()*64+edge.move.to()]=int(cfg.order*std::sqrt(edge.p));
        captures+=bool(edge.move.is_capture());
    }
    limits.root_order=order;
    const auto left=limits.time_left_ms, inc=std::max<I>(0,limits.inc_ms);
    const int horizon=limits.movestogo>0?limits.movestogo:30;
    double base=std::max(1.,double(left)/horizon+.75*inc);
#ifdef ROHU_STUDY02
    base*=baseScale/1000.;
#endif
    if(cap) base=std::min(base,cap/1.5);
    // Approximate the smaller search budget at 600 effective nodes per clock ms.
    double nodes=limits.max_nodes?double(limits.max_nodes):600.*base;
    int bucket=nodes<3000?0:nodes<10000?1:2;
    float x[]={bucket==0?1500.f:bucket==1?5000.f:15000.f,float(legal.count),
        float(popcount(b.occupancy_all())),float(b.in_check()),float(captures),0,0,0,0,
        root.value,root.sigma,root.entropy,root.error,root.gain,root.risk,std::abs(root.value)};
    for(int c=0;c<4;++c)for(auto edges:root.links.in[c])x[5+c]+=popcount(edges);
    const double mean[]={mean0,mean1,mean2}, sd[]={sd0,sd1,sd2};
    double voc=predict(x);
#ifdef ROHU_G8
    limits.dynamic_stop=clock && stopMode;
    limits.trace_steps=trace;
    limits.root_voc=voc;
    limits.root_entropy=root.entropy;
    limits.stop_scale=stopScale;
#endif
    double z=(voc-mean[bucket])/std::max(1e-6,sd[bucket]);
    double mult=std::clamp(1+.001*strength*z,.55,1.75);
    if(clock){
        I budget=std::min<I>(left/4,I(std::round(base*mult)));
        if(left<150)budget=std::min<I>(budget,left/45+inc/2);
        if(cap)budget=std::min<I>(budget,cap);
        limits.movetime_ms=std::max<I>(1,budget);
    }else if(bare && cap)limits.movetime_ms=cap;
    else if(limits.movetime_ms>0)limits.movetime_ms=std::max<I>(1,limits.movetime_ms-2);
    if(diagnostics){
        std::ostringstream info;
        info<<std::setprecision(10)<<"info string g7 "<<voc<<" "<<mult<<" "<<limits.movetime_ms;
        for(float v:x)info<<" "<<v;
        search::write_line(info.str());
    }
    search::go(b,limits,true);
}
}
int main(){
    initialize();
    rohu::uci::loop();
    return 0;
}
