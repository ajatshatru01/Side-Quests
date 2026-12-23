"""Launch with python -u uci.py or the bundled launcher."""
import sys,threading,time
from native import run as search,load,chess,lib,Tree

def main():
    board=chess.Board()
    model=load()
    tree=Tree()
    flags=0
    switches={"EdgeAttention":1,"Tactics":2,"Reuse":16,"Incremental":32,"SEE":64,"Ensemble":128,"LearnedRisk":256,"Transpositions":512}
    stop=threading.Event()
    worker=None
    def run(b,limits):
        stm="w" if b.turn else "b"
        sec=None
        if "movetime" in limits:
            sec=max(.001,(limits["movetime"]-5)/1000)
        elif stm+"time" in limits:
            left=limits[stm+"time"]/1000
            sec=max(.001,min(left*.25,left/max(1,limits.get("movestogo",32))+.00075*limits.get(stm+"inc",0)))
        default=32768 if "infinite" in limits else (10**10 if sec is not None else 256)
        count=limits.get("nodes",default)
        t=time.monotonic()
        m,s,*_=search(b,model,flags,count,sec if sec is not None else -1,limits.get("depth",96),tree=tree)
        if "infinite" in limits: stop.wait()
        print(f"info string G5 normalized_entropy={s[2]:.4f} value={s[0]:.4f} sigma={s[1]:.4f} gain_bits={s[10]:.7f} reused={int(s[9])} extensions={int(s[11])} tt_hits={int(s[12])} shared={int(s[13])} risk={s[14]:.4f}",flush=True)
        print(f"info depth {int(s[5])} nodes {int(s[4])} time {int(1000*(time.monotonic()-t))} pv {m.uci()}",flush=True)
        print("bestmove",m.uci(),flush=True)
    for line in sys.stdin:
        tokens=line.strip().split()
        if not tokens: continue
        cmd=tokens[0]
        if cmd=="isready":
            print("readyok",flush=True)
            continue
        if worker:
            stop.set(); lib.cancel3(1)
            worker.join()
            worker=None
        if cmd=="quit": break
        if cmd=="uci":
            print("id name Rohu G5\nid author Rohu Project")
            print("option name Entropy type combo default gain var gain var risk var off")
            for name in switches:
                print(f"option name {name} type check default true")
            print("uciok",flush=True)
        if cmd=="ucinewgame":
            board=chess.Board()
            tree=Tree()
        if cmd=="setoption" and len(tokens)>=5:
            name,value=tokens[2],tokens[4]
            if name=="Entropy": flags=(flags&~1036)|{"off":4,"gain":0,"risk":1024}.get(value,0)
            bit=switches.get(name,0)
            flags=(flags&~bit) if value=="true" else (flags|bit)
            tree=Tree()
        if cmd=="position":
            mark=tokens.index("moves") if "moves" in tokens else len(tokens)
            board=chess.Board() if tokens[1]=="startpos" else chess.Board(" ".join(tokens[2:mark]))
            for m in tokens[mark+1:]: board.push_uci(m)
        if cmd=="go":
            limits={key:int(tokens[i+1]) for i,key in enumerate(tokens[:-1]) if tokens[i+1].isdigit()}
            if "infinite" in tokens: limits["infinite"]=1
            stop.clear(); lib.cancel3(0)
            worker=threading.Thread(target=run,args=(board.copy(),limits))
            worker.start()
    if worker:
        stop.set(); lib.cancel3(1)
        worker.join()

if __name__=="__main__": main()
