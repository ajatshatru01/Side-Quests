"""Paired G5 ablations. Each game starts from the same line with colors swapped."""
from native import ROOT,chess,load,run,Tree
from concurrent.futures import ProcessPoolExecutor
import chess.engine
from pathlib import Path
import json, time,sys,hashlib,os

lines="""Alekhine e2e4 g8f6 e4e5 f6d5 d2d4 d7d6
Benoni d2d4 g8f6 c2c4 c7c5 d4d5 e7e6 b1c3
Catalan d2d4 g8f6 c2c4 e7e6 g1f3 d7d5 g2g3
EnglishSymmetric c2c4 c7c5 b1c3 b8c6 g2g3 g7g6
Italian e2e4 e7e5 g1f3 b8c6 f1c4
Pirc e2e4 d7d6 d2d4 g8f6
Scotch e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4
Vienna e2e4 e7e5 b1c3 g8f6 f1c4
FourKnights e2e4 e7e5 g1f3 b8c6 b1c3 g8f6
Philidor e2e4 e7e5 g1f3 d7d6 d2d4
Rossolimo e2e4 c7c5 g1f3 b8c6 f1b5
Tarrasch e2e4 e7e6 d2d4 d7d5 b1d2
SlavExchange d2d4 d7d5 c2c4 c7c6 c4d5 c6d5
Trompowsky d2d4 g8f6 c1g5
Bogo d2d4 g8f6 c2c4 e7e6 g1f3 f8b4
Larsen b2b3 d7d5 c1b2 g8f6"""
openings=[s.split() for s in lines.splitlines()]
old=ROOT.parent/"classic"/"rohu.exe"
import importlib.util
spec=importlib.util.spec_from_file_location("old_native",ROOT.parent/"g4/native.py")
g4=importlib.util.module_from_spec(spec)
spec.loader.exec_module(g4)
arms={
    "previous":("g5",0,"G4",0,False),
    "timed_previous":("g5",0,"G4",0,True),
    "baseline":("g5",0,"classical",0,True),
    "incremental":("g5",0,"g5",32,True),
    "ensemble":("g5",0,"g5",128,False),
    "risk":("g5",0,"g5",256,False),
    "timed_risk":("g5",0,"g5",256,True),
    "see":("g5",0,"g5",64,False),
    "timed_see":("g5",0,"g5",64,True),
    "tt":("g5",0,"g5",512,False),
    "entropy":("g5",0,"g5",4,False),
    "timed_entropy":("g5",0,"g5",4,True),
    "gain":("g5",0,"g5",1024,False),
    "timed_gain":("g5",0,"g5",1024,True),
    "sf1320":("g5",0,"sf1320",0,True),
    "sf1600":("g5",0,"sf1600",0,True),
    "sf1800":("g5",0,"sf1800",0,True),
    "sf2000":("g5",0,"sf2000",0,True),
}
out=ROOT/"matches"
snapshot=ROOT.parents[1]/"experiments"/ROOT.name/"pairs.jsonl"
def records():
    """Read complete opening pairs and keep replay output separate from new runs."""
    if "--local" in sys.argv:
        files=out.glob("*.json")
        rows=[json.loads(p.read_text()) for p in files]
    else:
        rows=[json.loads(line) for line in snapshot.read_text().splitlines()]
    saved = {(r["arm"], r["opening"]): r for r in rows}
    selected = {r["arm"] for r in rows}
    expected = {(arm, line[0]) for arm in selected for line in openings}
    if not saved or len(saved) != len(rows) or set(saved) != expected or not selected <= arms.keys():
        raise ValueError("Expected one complete set of opening pairs per arm. Finish matches with --resume.")
    destination = out / ("local" if "--local" in sys.argv else "replay")
    destination.mkdir(parents=True, exist_ok=True)
    return saved, destination

def pair(job):
    arm,i=job
    name,*moves=openings[i]
    model_a,flag_a,model_b,flag_b,timed=arms[arm]
    a=load(model_a)
    b=g4.load() if model_b=='G4' else a
    rating=arm.startswith('sf')
    base,inc=(4.,.05) if rating else (2.,.03)
    u=None
    if model_b=="classical":
        u=chess.engine.SimpleEngine.popen_uci(str(old))
        u.configure({"UseAdaptiveLMR":False})
    elif model_b.startswith("sf"):
        u=chess.engine.SimpleEngine.popen_uci(os.environ["STOCKFISH"])
        u.configure({"Threads":1,"Hash":8,"UCI_LimitStrength":True,"UCI_Elo":int(model_b[2:])})
    result=[]
    try:
        for white in (True,False):
            board=chess.Board()
            for m in moves: board.push_uci(m)
            clocks={True:base,False:base}
            trees=[Tree(),g4.Tree() if model_b=="G4" else Tree()]
            reuse=extensions=hits=shared=0
            score=.5
            why="cap"
            token=object()
            samples=[0,0]
            gate=[0,0]
            for ply in range(201):
                outcome=board.outcome()
                if outcome or board.is_fifty_moves() or board.is_repetition(3):
                    why=outcome.termination.name if outcome else "draw"
                    if outcome and outcome.winner is not None: score=float(outcome.winner==white)
                    break
                if ply==200: break
                side=board.turn
                first=side==white
                t=time.monotonic()
                if not first and u:
                    answer=u.play(board,chess.engine.Limit(white_clock=clocks[True],black_clock=clocks[False],
                                  white_inc=inc,black_inc=inc),game=token)
                    m=answer.move
                else:
                    seconds=min(clocks[side]*.25,clocks[side]/32+.75*inc) if timed else None
                    if not first and model_b=="G4":
                        m,stats,*_=g4.run(board,b,0,1000000 if timed else 48,seconds if timed else -1,tree=trees[1])
                        n=int(stats[4])
                    else:
                        m,stats,*_=run(board,a if first else b,flag_a if first else flag_b,
                                       1000000 if timed else 48,seconds if timed else -1,tree=trees[int(not first)])
                        n=int(stats[4])
                        if first:
                            hits+=int(stats[12]);shared+=int(stats[13])
                            reuse+=int(stats[9]); extensions+=int(stats[11])
                            gate[0]+=int(stats[6])
                            gate[1]+=int(stats[7])
                    samples[int(not first)]+=n
                elapsed=time.monotonic()-t
                if timed:
                    clocks[side]-=elapsed
                    if clocks[side]<=0:
                        score=float(not first)
                        why="timeout"
                        break
                    clocks[side]+=inc
                assert m in board.legal_moves
                board.push(m)
            result.append(dict(white=white,score=score,reason=why,gate=gate,hits=hits,shared=shared,reuse=reuse,extensions=extensions,samples=samples,
                               moves=[m.uci() for m in board.move_stack]))
    finally:
        if u: u.quit()
    data=dict(clock=[base,inc] if timed else None,arm=arm,opening=name,settings=arms[arm],games=result)
    (out/f"{arm}-{i:02}.json").write_text(json.dumps(data))
    return arm

if __name__=="__main__":
    out.mkdir(exist_ok=True)
    for line in openings:
        board=chess.Board()
        for move in line[1:]: board.push_uci(move)
    selected=[arg for arg in sys.argv[1:] if arg!="--resume"] or list(arms)
    assert set(selected)<=arms.keys()
    if 'baseline' in selected:
        print("0.8 SHA-256",hashlib.sha256(old.read_bytes()).hexdigest(),flush=True)
    jobs=[(arm,i) for i in range(len(openings)) for arm in selected
          if "--resume" not in sys.argv or not (out/f"{arm}-{i:02}.json").exists()]
    with ProcessPoolExecutor(int(os.environ.get("G5_WORKERS","6"))) as pool:
        for i,arm in enumerate(pool.map(pair,jobs)):
            if (i+1)%5==0: print(2*(i+1),"games",flush=True)
