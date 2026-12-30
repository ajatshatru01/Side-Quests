// One persistent pair of UCI processes per worker. All timed work stays here.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <io.h>
#include <fcntl.h>
#include <chrono>
#include <iostream>
#include <sstream>
#include <unordered_map>
#include <stdexcept>
#include "board.hpp"
#include "movegen.hpp"
#include "attacks.hpp"
#include "zobrist.hpp"
#include "../engines/g8/model.hpp"
using namespace rohu;
using namespace std;
using Clock = chrono::steady_clock;
using Ns = long long;

void require(bool ok, const char* why) {
    if (!ok) throw runtime_error(why);
}

struct Engine {
    HANDLE input, output, process;
    string pending;
    Engine(const char* path) {
        SECURITY_ATTRIBUTES sa{sizeof(sa), nullptr, TRUE};
        HANDLE r,w;
        require(CreatePipe(&r,&input,&sa,0) && CreatePipe(&output,&w,&sa,0)
             && SetHandleInformation(input,HANDLE_FLAG_INHERIT,0)
             && SetHandleInformation(output,HANDLE_FLAG_INHERIT,0), "pipe setup");
        STARTUPINFOA si{};
        si.cb=sizeof(si);
        si.dwFlags=STARTF_USESTDHANDLES;
        si.hStdInput=r;
        si.hStdOutput=w;
        si.hStdError=GetStdHandle(STD_ERROR_HANDLE);
        PROCESS_INFORMATION pi{};
        string command="\""+string(path)+"\"";
        require(CreateProcessA(path,command.data(),nullptr,nullptr,TRUE,CREATE_NO_WINDOW,
                               nullptr,nullptr,&si,&pi), "engine launch");
        CloseHandle(pi.hThread);
        CloseHandle(r);
        CloseHandle(w);
        process=pi.hProcess;
    }
    ~Engine() {
        CloseHandle(input);
        if (WaitForSingleObject(process,300)!=WAIT_OBJECT_0) TerminateProcess(process,1);
        CloseHandle(output);
        CloseHandle(process);
    }
    void send(string s) {
        DWORD n;
        s+='\n';
        require(WriteFile(input,s.data(),DWORD(s.size()),&n,nullptr) && n==s.size(),"engine write");
    }
    string line() {
        while (true) {
            auto end=pending.find('\n');
            if (end!=string::npos) {
                string s=pending.substr(0,end);
                pending.erase(0,end+1);
                if (!s.empty() && s.back()=='\r') s.pop_back();
                return s;
            }
            char buf[4096];
            DWORD n;
            require(ReadFile(output,buf,sizeof(buf),&n,nullptr) && n,"engine disconnected");
            pending.append(buf,n);
            require(pending.size()<1048576,"oversized UCI line");
        }
    }
    void init(string opts) {
        send("uci");
        string options;
        for (string s;(s=line())!="uciok";) options+=s+"\n";
        istringstream in(opts);
        string name;
        int value;
        while (in>>name>>value) {
            auto pos=options.find("option name "+name+" type spin ");
            require(pos!=string::npos,"unknown spin option");
            auto spec=options.substr(pos,options.find('\n',pos)-pos);
            require(value>=stoi(spec.substr(spec.find(" min ")+5)) &&
                    value<=stoi(spec.substr(spec.find(" max ")+5)), "option out of range");
            send("setoption name "+name+" value "+to_string(value));
        }
    }
    void reset() {
        send("ucinewgame\nisready");
        while (line()!="readyok") {}
    }
};

string game(Engine* engines[],int white,int ms,int inc,int nodes,string opening) {
    Board b;
    b.set_fen(STARTPOS_FEN);
    unordered_map<Key,int> reps;
    bool repeated=false;
    int ply=0;
    string pos="position startpos moves";
    auto play=[&](string s) {
        Move m=b.parse_uci_move(s);
        require(!m.is_null() && m.to_uci()==s && b.make_move(m),"illegal move");
        pos+=" "+s;
        ++ply;
        repeated |= ++reps[b.hash_key()]>=2;
    };
    reps[b.hash_key()]=1;
    istringstream book(opening);
    for (string s;book>>s;) play(s);
    for(int i=0;i<2;i++) engines[i]->reset();
    Ns left[2]={ms*1000000LL,ms*1000000LL};
    ostringstream out;
    out<<"{\"white\":"<<white<<",\"moves\":[";
    int steps=0;
    auto finish=[&](const char* reason,double score=.5) {
        out<<"],\"reason\":\""<<reason<<"\",\"score\":"<<score<<"}";
        return out.str();
    };
    for (;;) {
        int side=b.side_to_move()==WHITE?0:1;
        MoveList legal;
        movegen::generate_legal(b,legal);
        if (!legal.count) return b.in_check()?finish("CHECKMATE",side):finish("STALEMATE");
        if (b.insufficient_material()) return finish("INSUFFICIENT_MATERIAL");
        if (b.halfmove_clock()>=100) return finish("FIFTY_MOVES");
        if (reps[b.hash_key()]>=3) return finish("THREEFOLD_REPETITION");
        if (repeated || b.halfmove_clock()==99) {
            for (Move m:legal) {
                b.make_move(m);
                auto it=reps.find(b.hash_key());
                bool claim=it!=reps.end() && it->second>=2;
                bool fifty=false;
                if (b.halfmove_clock()>=100) {
                    MoveList replies;
                    movegen::generate_legal(b,replies);
                    fifty=replies.count>0;
                }
                b.unmake_move(m);
                if (fifty) return finish("FIFTY_MOVES");
                if (claim) return finish("THREEFOLD_REPETITION");
            }
        }
        if (ply>=240) return finish("CAP");
        auto& e=*engines[white^side];
        string go=nodes?"go nodes "+to_string(nodes):
            "go wtime "+to_string(max(1LL,left[0]/1000000))+
            " btime "+to_string(max(1LL,left[1]/1000000))+
            " winc "+to_string(inc)+" binc "+to_string(inc);
        string cmd=pos+"\n"+go;
        auto start=Clock::now();
        e.send(move(cmd));
        string best;
        Ns count=0;
        int depth=0;
        bool exact=false;
        for (;;) {
            string s=e.line();
            if (!s.compare(0,9,"bestmove ")) {
                best=s.substr(9,s.find(' ',9)-9);
                break;
            }
            if (!s.compare(0,23,"info string totalnodes ")) {
                count=stoll(s.substr(23));
                exact=true;
            } else if (!s.compare(0,11,"info depth ")) {
                depth=stoi(s.substr(11));
                auto k=s.find(" nodes ");
                if (k!=string::npos && !exact) count=stoll(s.substr(k+7));
            }
        }
        Ns dt=chrono::duration_cast<chrono::nanoseconds>(Clock::now()-start).count();
        require(best.size()>=4 && best.size()<=5 &&
                best.find_first_not_of("abcdefgh12345678qnr")==string::npos,"invalid bestmove");
        if (steps++) out<<",";
        out<<"[\""<<best<<"\","<<dt<<","<<count<<","<<depth<<","<<exact<<"]";
        if (!nodes && (left[side]-=dt)<=0) return finish("FLAG",side);
        left[side]+=inc*1000000LL;
        play(best);
    }
}

int main(int argc,char** argv) try {
    if (argc==2 && string(argv[1])=="predict") {
        _setmode(_fileno(stdin),_O_BINARY); float x[17];
        while (fread(x,sizeof(float),17,stdin)==17) printf("%.17g\n",estimate(x));
        return 0;
    }
    require(argc==6,"expected engine A, engine B, base, increment, nodes");
    // Ensure orphaned engines cannot keep running if the supervisor kills this worker.
    HANDLE job=CreateJobObjectA(nullptr,nullptr);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    require(SetInformationJobObject(job,JobObjectExtendedLimitInformation,&limits,sizeof(limits))
            && AssignProcessToJobObject(job,GetCurrentProcess()),"job setup");
    zobrist::init();
    attacks::init();
    Engine a(argv[1]),b(argv[2]);
    Engine* engines[]={&a,&b};
    string line;
    for (auto e:engines) {
        getline(cin,line);
        e->init(line);
    }
    while (getline(cin,line)) {
        int first=line.at(0)-'0';
        require(first==0 || first==1,"bad color");
        auto run=[&](int w){return game(engines,w,stoi(argv[3]),stoi(argv[4]),stoi(argv[5]),line.substr(1));};
        auto g=run(first);
        cout<<"["<<g<<","<<run(1-first)<<"]"<<endl;
    }
    return 0;
} catch (const exception& e) {
    cerr<<e.what()<<endl;
    return 1;
}
