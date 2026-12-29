// Same graph features, inference and root hints as the research DLL. No Python at runtime.
#include "search.cpp"
#include "joint_uci.hpp"
#include "uci.hpp"
#include <iostream>

namespace joint {
#include "cache/joint_weights.hpp"
static Config cfg{Hybrid,0,96,0,0,-1,defaultOrder,1650,250,defaultEntropy,defaultGain,defaultRisk,2000,1000};
struct Option { const char* name; int* value; int lo,hi; };
static Option options[] = {
    {"Order",&cfg.order,0,50000}, {"Entropy",&cfg.entropy,-1000,1000},
    {"Gain",&cfg.gain,-1000,1000}, {"Risk",&cfg.risk,-1000,1500},
    {"Kappa",&cfg.kappa,0,4000}
};
void identify(){
    std::cout<<"id name Rohu G6 Joint Native\nid author Rohu Project\n";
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
    if(popcount(b.occupancy_all())>32 || !b.pieces_bb(WHITE,KING) || !b.pieces_bb(BLACK,KING)){
        search::write_line("bestmove 0000");
        return;
    }
    Node root;
    Model{weights,cfg}.expand(root,b);
    int order[4096]={};
    for(const auto& edge:root.edges)
        order[edge.move.from()*64+edge.move.to()]=int(cfg.order*std::sqrt(edge.p));
    limits.root_order=order;
    if(!limits.infinite && limits.movetime_ms<0 && limits.time_left_ms>=0){
        const auto left=limits.time_left_ms;
        const auto inc=std::max<std::int64_t>(0,limits.inc_ms);
        const int horizon=limits.movestogo>0?limits.movestogo:30;
        const float mult=std::clamp(std::exp(.001f*cfg.kappa*root.priority),.35f,2.75f);
        const auto base=std::max<std::int64_t>(1,std::int64_t(double(left)/horizon+.75*inc));
        auto budget=std::min<std::int64_t>(left/4,std::int64_t(base*mult));
        // Reduce expenditure before the increment becomes the only remaining time.
        if(left<150)budget=std::min<std::int64_t>(budget,left/45+inc/2);
        limits.movetime_ms=std::max<std::int64_t>(1,budget);
    }else if(limits.movetime_ms>0){
        limits.movetime_ms=std::max<std::int64_t>(1,limits.movetime_ms-2);
    }
    search::go(b,limits,true);
}
}

int main(){
    initialize();
    rohu::uci::loop();
    return 0;
}
