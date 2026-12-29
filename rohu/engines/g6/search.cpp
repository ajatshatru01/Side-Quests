// G6 search, derived from Rohu G5. All arms share the same graph and policy.
#include "readout.hpp"
#include "../g5/see.hpp"
#include "search.hpp"
#include <unordered_map>
#include <sstream>
#include <atomic>
#include <memory>
using Clock=std::chrono::steady_clock;
static std::atomic<bool> stopped{false};
API void cancel3(int flag){stopped.store(flag!=0);}
struct Node;
struct Edge{
    Move move;
    float p=0,q=0,m2=0,mass=0;
    int visits=0;
    std::shared_ptr<Node> child;
    bool forcing=false;
};
struct Node{
    Links links;
    float risk=0,error=0,priority=0,scale=1;
    int ply=0;
    bool reset=false;
    std::vector<Edge> edges;
    float gain=0,value=0,sigma=0,entropy=0;
    int n=0;
    bool extend=false;
};
static float bits(float p){
    p=std::clamp(p,1e-7f,1.f-1e-7f);
    return -p*std::log2(p)-(1-p)*std::log2(1-p);
}
enum Arm { Hybrid, A0, A1, A2, A3, Variance, Weighted, Classic };
struct Config {
    int arm,nodes,depth,ms,clock,bank,order;
    int cpuct,fpu,entropy,gain,risk,kappa,gamma;
};
API void initialize(){init3();search::init();}
API void reset6(){search::clear_tables();}

struct Model {
    const float* w;
    const Config& cfg;
    void eval(Node& node,Board& b,const MoveList& list,const Links* parent,Move last){
        Features f;
        Graph graph(b,parent,last);
        node.links=graph;
        encode(b,list,w,f,graph,true);
        float z[145]={},ctx[36],out[10];
        readout(f,w,z,ctx);
        const float* meta=w+48881;
        const float* a=meta+6;
        for(int i=0;i<145;i++)z[i]=(z[i]-a[i])*a[i+145];
        a+=290;
        for(float& v:out){
            float h[32];
            linear<145,32>(z,a,h);a+=146*32;
            linear<32,1,false>(h,a,&v);a+=33;
        }
        float values[4];
        for(int j=0;j<4;j++){
            values[j]=std::tanh(out[j]+.2f*out[j+4]);
            node.value+=values[j]*.25f;
        }
        node.risk=1/(1+std::exp(-out[8]/meta[0]));
        node.error=.02f+std::max(0.f,out[9])+std::log1p(std::exp(-std::abs(out[9])));
        for(float v:values)node.sigma+=(v-node.value)*(v-node.value)*.25f;
        node.sigma=std::sqrt(node.sigma);
        // Mutual information between a uniformly sampled head and binary score.
        node.gain=bits(.5f+.5f*node.value);
        for(float v:values)node.gain-=.25f*bits(.5f+.5f*v);
        node.gain=std::max(0.f,node.gain);
        bool evade=b.in_check();
        float mx=-1e30f,sum=0;
        node.edges.resize(list.count);
        for(int i=0;i<list.count;i++){
            float p=f.moves[i][32];
            for(int k=0;k<36;k++)p+=.1f*f.moves[i][k]*ctx[k];
            auto m=list[i];
            {
                // Examine checks, promotions and locally underdefended captures.
                auto t=m.to();
                int defenders=popcount(graph.in[1][t]);
                int attackers=popcount(graph.in[0][t]);
                bool capture=m.is_capture()&&(attackers>defenders||m.is_en_passant());
                if(m.is_capture()){
                    int delta=see(b,m,graph,true);
                    // Exchange values affect priors and extensions only.
                    p+=std::clamp(delta/320.f,-1.35f,1.35f);
                    capture=delta>=0;
                }
                bool check=false;
                if(!evade&&!capture&&!m.is_promotion()){
                    b.make_move(m);check=b.in_check();b.unmake_move(m);
                }
                bool forcing=evade||capture||check||m.is_promotion();
                node.edges[i].forcing=forcing;
                if(forcing&&!evade)p+=.30f;
            }
            node.edges[i].move=list[i];node.edges[i].p=p;mx=std::max(mx,p);
        }
        for(auto& e:node.edges)sum+=e.p=std::exp(e.p-mx);
        for(auto& e:node.edges){
            e.p/=sum;
            node.entropy-=e.p*std::log2(std::max(e.p,1.e-25f));
        }
        if(list.count>1)node.entropy/=std::log2(float(list.count));
        float info=std::clamp((node.gain-meta[1])/(3*meta[2]),0.f,1.f);
        node.priority=.001f*(cfg.entropy*(node.entropy-.55f)+cfg.gain*(info-meta[3])
                             +cfg.risk*(node.risk-meta[4]));
        if(cfg.arm==A2)node.scale=std::clamp(1+node.priority,.5f,2.2f);
        for(auto& e:node.edges)if(e.forcing&&(evade||e.p>.12f))node.extend=true;
    }
    void expand(Node& node,Board& b,const Links* parent=nullptr,Move last=MOVE_NULL){
        MoveList l;movegen::generate_legal(b,l);
        if(!l.count){node.value=b.in_check()?-1:0;return;}
        if(b.is_repetition()||b.halfmove_clock()>=100||b.insufficient_material())return;
        eval(node,b,l,parent,last);
    }
};
static Edge* choose(Node& node,const Config& cfg,bool root){
    float visited=0;
    if(!root)for(auto& e:node.edges)if(e.visits)visited+=e.p;
    float fpu=node.value-.001f*cfg.fpu*std::sqrt(visited);
    float best=-1e30f,scale=.001f*cfg.cpuct*node.scale*std::sqrt(1.f+node.n);
    Edge* choice=nullptr;
    for(auto& e:node.edges){
        float q=e.visits?e.q:fpu;
        float exploration=scale*e.p;
        if(cfg.arm==Variance){
            float sd=e.visits<2?1.f:std::sqrt(std::max(0.f,e.m2)/(e.visits-1));
            exploration=e.p*(sd*std::sqrt(2.f*node.n)+3*std::log(float(std::max(2,node.n))));
        }else if(cfg.arm==A1&&node.entropy>.35f){
            auto& src=e.child?*e.child:node;
            exploration+=std::min(.2f,2*src.gain+.18f*src.risk);
        }
        float score=q+exploration/(1+e.visits);
        if(score>best){best=score;choice=&e;}
    }
    return choice;
}

static int code(Move m){return m.from()+64*m.to()+4096*m.promotion_type();}
struct Tree{
    std::shared_ptr<Node> root;
    std::string start;
    std::vector<Move> history;
    int flags=-1;
    const float* model=nullptr;
};
API Tree* create_tree(){return new Tree;}
API void destroy_tree(Tree* t){delete t;}
API int run6(Tree* cache,const char* fen,const char* history,const float* w,const Config* config,
             float* stats){
    const auto& cfg=*config;
    int limit=cfg.nodes,depth=cfg.depth;
    int flags=cfg.arm;
    auto start=Clock::now();
    Board b;
    if(!b.set_fen(fen)||popcount(b.occupancy_all())>32)return -1;
    std::istringstream ss(history);std::string token;
    std::vector<Move> moves;
    while(ss>>token){
        auto m=b.parse_uci_move(token);
        if(m.is_null()||!b.make_move(m))return -1;
        moves.push_back(m);
    }
    Model model{w,cfg};
    Tree local;
    Tree& tree=cache?*cache:local;
    auto& prev=tree.history;
    if(tree.model!=w||tree.flags!=flags||tree.start!=fen||prev.size()>moves.size()||
       !std::equal(prev.begin(),prev.end(),moves.begin()))tree.root.reset();
    for(size_t k=prev.size();tree.root&&k<moves.size();k++){
        std::shared_ptr<Node> found;
        for(auto& e:tree.root->edges)if(e.move==moves[k]){found=e.child;break;}
        tree.root=std::move(found);
    }
    tree.model=w;tree.flags=flags;tree.start=fen;prev=moves;
    if(!tree.root||tree.root->n>100000){
        tree.root=std::make_shared<Node>();if(cfg.arm!=Classic)model.expand(*tree.root,b);
    }
    Node& root=*tree.root;
    int inherited=root.n;
    stats[9]=inherited;stats[10]=root.gain;
    stats[0]=root.value;stats[1]=root.sigma;stats[2]=root.entropy;stats[3]=root.error;
    stats[14]=root.risk;
    bool adaptive=cfg.arm==A3||cfg.arm==Hybrid;
    float mult=adaptive?std::clamp(std::exp(.001f*cfg.kappa*root.priority),.35f,2.75f):1;
    int ms=cfg.ms;
    if(cfg.clock>=0)ms=std::max(1,std::min(cfg.clock/4,int(ms*mult)));
    stats[6]=mult;
    if(cfg.arm==Hybrid||cfg.arm==Classic){
        int order[4096]={};
        for(auto& e:root.edges)
            order[e.move.from()*64+e.move.to()]=int(cfg.order*std::sqrt(e.p));
        SearchLimits limits;
        limits.root_order=cfg.arm==Classic?nullptr:order;
        limits.cancel=&stopped;
        limits.max_nodes=limit;
        limits.max_depth=depth;
        limits.movetime_ms=ms;
        auto result=search::go(b,limits,false);
        stats[4]=result.nodes;stats[5]=result.depth;stats[7]=result.score;
        return result.best_move.is_null()?0:code(result.best_move);
    }
    // Only explicit game-bank mode can redistribute nodes across moves.
    bool bank=cfg.arm==A3&&cfg.bank>=0&&ms<0;
    int cap=limit;
    if(bank){
        int balance=cfg.bank-3*limit;
        cap=std::min(cfg.bank,int(2.75f*limit));
        limit=std::clamp(int((limit+.25f*balance)*mult),1,std::max(1,cap));
    }
    int target=limit;
    stats[15]=target;
    if(root.edges.empty())return 0;
    Edge* best=nullptr;
    for(auto& e:root.edges){
        b.make_move(e.move);
        if(b.in_check()){
            MoveList replies;movegen::generate_legal(b,replies);
            if(!replies.count)best=&e;
        }
        b.unmake_move(e.move);
        if(best)break;
    }
    int expanded=0,extensions=0,hits=0,shared=0;
    // Search-local table. Reversible paths reuse static evaluation only.
    // Full nodes merge only after a zeroing move at equal depth.
    std::unordered_map<Key,std::shared_ptr<Node>> table;
    int maxdepth=0;
    if(best){best->visits++;best->q=1;best->mass++;root.n++;maxdepth=1;}
    else while(root.n-inherited<limit&&!stopped.load()){
        if(ms>=0&&std::chrono::duration<double,std::milli>(Clock::now()-start).count()>=ms)break;
        Node* node=&root;
        Edge* path[128];int d=0;bool extended=false;
        while(!node->edges.empty()&&d<depth&&d<128){
            auto e=choose(*node,cfg,node==&root);node->n++;
            path[d++]=e;
            b.make_move(e->move);
            if(!e->child){
                auto key=b.hash_key();
                auto it=table.find(key);
                if(it!=table.end()&&b.halfmove_clock()<100&&!b.is_repetition()){
                    auto& prev=*it->second;
                    hits++;
                    if(b.halfmove_clock()==0&&prev.reset&&prev.ply==d){
                        e->child=it->second;
                        node=e->child.get();shared++;
                        continue;
                    }
                    // Copy static estimates. Never import history-sensitive visits.
                    e->child=std::make_shared<Node>(prev);
                    node=e->child.get();
                    node->n=0;node->ply=d;node->reset=b.halfmove_clock()==0;
                    for(auto& choice:node->edges){
                        choice.child.reset();choice.visits=0;choice.q=choice.mass=choice.m2=0;
                    }
                }else{
                    e->child=std::make_shared<Node>();
                    model.expand(*e->child,b,&node->links,e->move);
                    node=e->child.get();expanded++;
                    node->ply=d;node->reset=b.halfmove_clock()==0;
                    if(!node->edges.empty())table.emplace(key,e->child);

                }
                if(!extended&&node->extend&&d<depth&&d<128){
                    extended=true;extensions++;continue;
                }
                break;
            }
            node=e->child.get();
        }
        maxdepth=std::max(d,maxdepth);
        float v=node->value;
        float weight=1;
        if(cfg.arm==Weighted)
            weight=node->edges.empty()?4.f:std::clamp(std::pow(w[48881+5]/node->error,.001f*cfg.gamma),.25f,4.f);
        while(d){
            auto e=path[--d];
            b.unmake_move(e->move);v=-v;
            e->visits++;
            e->mass+=weight;
            float delta=v-e->q;
            e->q+=delta*weight/e->mass;
            if(cfg.arm==Variance)e->m2+=delta*(v-e->q);
        }
        int n=root.n-inherited;
        if(bank&&n>=24&&root.edges.size()>1&&
           (n==target/4||n==target/2||n==3*target/4||n==target)){
            Edge *first=nullptr,*second=nullptr;
            for(auto& e:root.edges){
                if(!first||e.visits>first->visits){second=first;first=&e;}
                else if(!second||e.visits>second->visits)second=&e;
            }
            float share=float(first->visits)/root.n;
            float gap=first->q-(second->visits?second->q:root.value);
            if(n==target){
                if(root.risk>.22f&&(gap<0||share<.45f))limit=std::min(cap,target+target/2);
            }else if((first->visits-second->visits>target-n&&gap>=-.02f)||
                     (root.risk<.10f&&share>.70f&&gap>.08f))break;
        }
    }
    stats[4]=float(root.n-inherited);stats[5]=float(maxdepth);stats[7]=float(expanded);stats[11]=float(extensions);
    bool mate=best!=nullptr;
    int i=0;
    for(auto& e:root.edges){

        if(!mate&&(!best||e.visits>best->visits||(e.visits==best->visits&&e.p>best->p)))best=&e;
        i++;
    }
    stats[8]=float(i);
    stats[12]=hits;stats[13]=shared;stats[14]=root.risk;
    return code(best->move);
}


