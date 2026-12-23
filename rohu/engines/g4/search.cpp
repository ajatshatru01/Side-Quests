#include "g4.cpp"
#include <sstream>
#include <atomic>
#include <memory>
using Clock=std::chrono::steady_clock;
static std::atomic<bool> stopped{false};
API void cancel3(int flag){stopped.store(flag!=0);}
struct Node;
struct Edge{
    Move move;
    float p=0,sum=0;
    int visits=0;
    std::shared_ptr<Node> child;
    bool forcing=false;
};
struct Node{
    std::vector<Edge> edges;
    float gain=0,value=0,sigma=0,entropy=0;
    int n=0;
    bool active=false,extend=false,legacy=false;
};
static float bits(float p){
    p=std::clamp(p,1e-7f,1.f-1e-7f);
    return -p*std::log2(p)-(1-p)*std::log2(1-p);
}
struct Model {
    const float* w;
    int flags; // 1 uniform edges, 2 no tactics, 4 no gain, 8 legacy, 16 fresh tree
    void eval(Node& node,Board& b,const MoveList& list){
        Features f;
        Graph graph(b);
        encode(b,list,w,f,graph,!(flags&1));
        const float* a=w+28867;
        float scores[32][2]={},z[144]={};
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
        float h[96],ctx[36],values[4];
        a+=98;
        linear<144,96>(z,a,h);a+=145*96;
        linear<144,36,false>(z,a,ctx);a+=145*36;
        for(int j=0;j<4;j++){
            float v=a[96+j];
            for(int k=24*j;k<24*(j+1);k++)v+=a[k]*h[k];
            values[j]=std::tanh(v);node.value+=values[j]*.25f;
        }
        for(float v:values)node.sigma+=(v-node.value)*(v-node.value)*.25f;
        node.sigma=std::sqrt(node.sigma);
        // Mutual information between a uniformly sampled head and binary score.
        node.gain=bits(.5f+.5f*node.value);
        for(float v:values)node.gain-=.25f*bits(.5f+.5f*v);
        node.gain=std::max(0.f,node.gain);
        node.legacy=flags&8;
        bool evade=b.in_check();
        float mx=-1e30f,sum=0;
        node.edges.resize(list.count);
        for(int i=0;i<list.count;i++){
            float p=f.moves[i][32];
            for(int k=0;k<36;k++)p+=.1f*f.moves[i][k]*ctx[k];
            auto m=list[i];
            if(!(flags&2)){
                // Examine checks, promotions and locally underdefended captures.
                auto t=m.to();
                int defenders=popcount(graph.in[1][t]);
                int attackers=popcount(graph.in[0][t]);
                bool capture=m.is_capture()&&(attackers>defenders||m.is_en_passant());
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
        node.active=!(flags&4)&&(node.legacy?(node.entropy>.50f&&node.sigma>.025f):node.entropy>.35f);
        for(auto& e:node.edges)if(e.forcing&&(evade||e.p>.12f))node.extend=true;
    }
    void expand(Node& node,Board& b){
        MoveList l;movegen::generate_legal(b,l);
        if(!l.count){node.value=b.in_check()?-1:0;return;}
        if(b.is_repetition()||b.halfmove_clock()>=100||b.insufficient_material())return;
        eval(node,b,l);
    }
};
static Edge* select(Node& node){
    float best=-1e30f,scale=1.65f*std::sqrt(1.f+node.n);
    Edge* choice=nullptr;
    for(auto& e:node.edges){
        float q=e.visits?e.sum/e.visits:node.value-.15f;
        float score=q+scale*e.p/(1+e.visits);
        if(node.active){
            auto& src=e.child?*e.child:node;
            if(node.legacy)score+=node.entropy*std::min(.3f,2*src.sigma)/std::sqrt(1.f+e.visits);
            else score+=std::min(.18f,24*src.gain)/(1.f+e.visits);
        }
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
API int run4(Tree* cache,const char* fen,const char* history,const float* w,int flags,int limit,
             double seconds,int depth,float* stats,int* codes,float* visits,float* priors){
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
    Model model{w,flags};
    Tree local;
    Tree& tree=cache&&!(flags&16)?*cache:local;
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
        tree.root=std::make_shared<Node>();model.expand(*tree.root,b);
    }
    Node& root=*tree.root;
    int inherited=root.n;
    stats[9]=inherited;stats[10]=root.gain;
    stats[0]=root.value;stats[1]=root.sigma;stats[2]=root.entropy;stats[3]=root.active;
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
    int expanded=0,extensions=0;
    int maxdepth=0,active=0;
    if(best){best->visits++;root.n++;maxdepth=1;}
    else while(root.n-inherited<limit&&!stopped.load()){
        if(seconds>=0&&std::chrono::duration<double>(Clock::now()-start).count()>=seconds)break;
        Node* node=&root;
        Edge* path[128];int d=0;bool extended=false;
        while(!node->edges.empty()&&d<depth&&d<128){
            auto e=select(*node);node->n++;
            path[d++]=e;
            b.make_move(e->move);
            if(!e->child){
                e->child=std::make_shared<Node>();
                node=e->child.get();expanded++;
                model.expand(*node,b);
                active+=node->active;
                if(!extended&&node->extend&&d<depth&&d<128){
                    extended=true;extensions++;continue;
                }
                break;
            }
            node=e->child.get();
        }
        maxdepth=std::max(d,maxdepth);
        float v=node->value;
        while(d){
            auto e=path[--d];
            b.unmake_move(e->move);v=-v;e->sum+=v;e->visits++;
        }
    }
    stats[4]=float(root.n-inherited);stats[5]=float(maxdepth);stats[6]=float(active);stats[7]=float(expanded);stats[11]=float(extensions);
    bool mate=best!=nullptr;
    int i=0;
    for(auto& e:root.edges){
        codes[i]=code(e.move);visits[i]=float(e.visits);priors[i]=e.p;
        if(!mate&&(!best||e.visits>best->visits||(e.visits==best->visits&&e.p>best->p)))best=&e;
        i++;
    }
    stats[8]=float(i);
    return code(best->move);
}
