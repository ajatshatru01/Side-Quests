#pragma once
#include "search.hpp"
#include "movegen.hpp"
#include <cmath>
#include <iomanip>
#include <sstream>

namespace rohu::stopping {
#ifdef ROHU_TRACE_ONLY
inline double estimate(const float*) {return 0;}
constexpr double center=0, spread=1;
#else
#include "model.hpp"
#endif

// Count all visits below each legal root move, including re-searches.
// Effort is an empirical distribution, not a posterior over exact move scores.
struct Monitor {
    const MoveList* moves=nullptr;
    double prev[MAX_MOVES]={}, visits[MAX_MOVES]={};
    double hprev=0,last_work=0,deadline=0,pred=0,entropy=0,delta=0,js=0;
    int last_score=0,stable=0,switches=0,decision=0;
    Move last=MOVE_NULL;
    std::uint64_t last_nodes=0;

    void add(Move m,std::uint64_t n){
        for(int i=0;i<moves->count;i++) if((*moves)[i]==m){
            visits[i]+=n;
            break;
        }
    }
    static double bits(double p){return p>0?-p*std::log2(p):0;}

    void update(const SearchLimits& limits,const SearchResult& r,int d,std::int64_t elapsed){
        double sum=0,lead=0,h=0;
        for(int i=0;i<moves->count;i++)sum+=visits[i];
        js=0;
        for(int i=0;i<moves->count;i++){
            double p=sum?visits[i]/sum:prev[i],q=prev[i];
            if((*moves)[i]==r.best_move)lead=p;
            h+=bits(p);
            if(d>1)js+=bits((p+q)*.5)-.5*(bits(p)+bits(q));
            prev[i]=p;
            visits[i]=0;
        }
        entropy=moves->count>1?h/std::log2(double(moves->count)):0;
        delta=d>1?hprev-entropy:0;
        const bool changed=d>1 && r.best_move!=last;
        stable=changed?0:stable+int(d>1);
        switches+=int(changed);
        double work=double(r.nodes-last_nodes);
        float x[]={float(limits.root_voc),float(limits.root_entropy),float(moves->count),
                   float(d),float(r.nodes),float(work),float(work/std::max(1.,last_work)),
                   float(std::abs(r.score)),float(std::abs(r.score-last_score)),
                   float(changed),float(stable),float(switches),
                   float(lead),float(entropy),float(delta),float(js),
                   float(1000*delta/std::max(1.,work))};
        pred=estimate(x);
        double z=(pred-center)/std::max(1e-6,spread);
        double fraction=std::clamp(.0005*limits.stop_scale*(1+.32*z),.20,.88);
        deadline=std::max(1.,std::round(fraction*limits.movetime_ms));
        if(limits.trace_steps){
            std::ostringstream info;
            info<<"info string step "<<r.best_move.to_uci()<<" "<<r.score<<" "<<elapsed<<std::setprecision(10);
            for(float v:x) info<<" "<<v;
            info<<" "<<pred;
            search::write_line(info.str());
        }
        hprev=entropy;last_nodes=r.nodes;last_work=work;last_score=r.score;last=r.best_move;
    }
    void report(const SearchResult& r){
        std::ostringstream info;
        info<<std::setprecision(9)<<"info string halt "<<decision<<" "<<r.depth<<" "<<last_nodes
            <<" "<<deadline<<" "<<pred<<" "<<entropy<<" "<<delta<<" "<<js<<" "<<stable<<" "<<switches;
        search::write_line(info.str());
    }
};
}
