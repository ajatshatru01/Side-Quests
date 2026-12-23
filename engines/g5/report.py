"""Audit saved matches and summarize scores with opening-paired sign flips."""
from collections import Counter
from matches import openings, arms, chess, records

def audit(game, opening, timed):
    board=chess.Board()
    assert game["moves"][:len(opening)]==opening
    for move in game["moves"]:
        board.push_uci(move)
    extra=len(game["moves"])-len(opening)
    assert 0<=extra<=200
    outcome=board.outcome()
    reason=game["reason"]
    score=.5
    if outcome:
        assert reason==outcome.termination.name
        if outcome.winner is not None:
            score=float(outcome.winner==game["white"])
    elif board.is_fifty_moves() or board.is_repetition(3):
        assert reason=="draw"
    elif reason=="timeout":
        assert timed
        score=float(board.turn!=game["white"])
    else:
        assert extra==200 and reason=="cap"
    assert score==game["score"]
    return score

def sign_flip(diffs):
    # Each opening contributes one signed difference in half-points.
    counts=Counter({0:1})
    for d in diffs:
        update=Counter()
        for total,k in counts.items():
            update[total+d]+=k
            update[total-d]+=k
        counts=update
    return sum(k for t,k in counts.items() if abs(t)>=abs(sum(diffs)))/2**len(diffs)

def report():
    saved, destination = records()
    import numpy as np
    comparisons=[]
    lines=["# Rohu G5 match results","",
        "Scores and W/D/L are for the first engine. Each row uses 16 openings played in both colors.",
        "Engine matches use 2 s + 30 ms. Stockfish calibration uses 4 s + 50 ms. Fixed games allow 48 new simulations per move, with immediate mates handled directly. Tactical extensions can add one evaluation per simulation.",
        "", "| Comparison | Budget | W/D/L | Points | Score | Pair +/=/- | Two-sided p | Caps | Flags |",
        "|---|---|---|---|---|---|---|---|---|"]
    names=["G5 vs G4","G5 vs G4","G5 vs 0.8","Incremental vs rebuild","Independent ensemble vs G4 value","Risk on vs off","Risk on vs off","SEE on vs off","SEE on vs off","Transpositions on vs off","Full bonus vs off","Full bonus vs off","Gain + risk vs risk","Gain + risk vs risk","G5 vs SF 1320","G5 vs SF 1600","G5 vs SF 1800","G5 vs SF 2000"]
    hits=shared=0
    extensions=reused=simulations=0
    anchors=[]
    gate=[0,0]
    work=[]
    for (arm,settings),label in zip(arms.items(),names,strict=True):
        if not any(k[0]==arm for k in saved): continue
        scores=[]
        reasons=Counter()
        diffs=[]
        visits=[0,0]
        turns=[0,0]
        for i,(name,*opening) in enumerate(openings):
            rec=saved[arm,name]
            assert (rec["arm"],rec["opening"],tuple(rec["settings"]))==(arm,name,settings)
            assert [g["white"] for g in rec["games"]]==[True,False]
            assert rec["clock"]==(([4,.05] if arm.startswith('sf') else [2,.03]) if settings[-1] else None)
            pair=[audit(g,opening,settings[-1]) for g in rec["games"]]
            for game in rec["games"]:
                if arm=="timed_previous":
                    hits+=game['hits'];shared+=game['shared']
                    extensions+=game['extensions']
                    reused+=game['reuse']
                    simulations+=game['samples'][0]
                    for j in range(2): gate[j]+=game["gate"][j]
                for j,n in enumerate(game["samples"]):
                    visits[j]+=n
                for ply in range(len(opening),len(game["moves"])):
                    turns[int((ply%2==0)!=game["white"])]+=1
            reasons.update(g["reason"] for g in rec["games"])
            diffs.append(int(2*sum(pair)-2))
            scores.extend(pair)
        if arm.startswith("sf"): anchors.append([(d+2)/4 for d in diffs])
        if arm in ("previous","timed_previous"):
            blocks=np.array([(d+2)/4 for d in diffs])
            estimates=np.random.default_rng(515).choice(blocks,(20000,len(blocks))).mean(1)
            l,h=np.quantile(estimates,[.025,.975])
            comparisons.append(f"- {'Timed' if settings[-1] else 'Fixed'} score {blocks.mean():.2%}, 95% opening bootstrap interval {l:.1%} to {h:.1%}.")
        print(arm,reasons)
        wdl="/".join(str(scores.count(x)) for x in (1,.5,0))
        pairs="/".join(str(sum((d>0)-(d<0)==x for d in diffs)) for x in (1,0,-1))
        budget="4+0.05" if arm.startswith("sf") else "2+0.03" if settings[-1] else "Fixed"
        if settings[-1] and settings[2] in ("G4","g5") and not reasons["timeout"]:
            work.append(f"| {label} | {visits[0]/turns[0]:.1f} | {visits[1]/turns[1]:.1f} |")
        lines.append(f"| {label} | {budget} | {wdl} | {sum(scores):g}/{len(scores)} | {sum(scores)/len(scores):.1%} | {pairs} | {sign_flip(diffs):.4g} | {reasons['cap']} | {reasons['timeout']} |")
    lines+=["","Pair counts show openings won, tied and lost on combined points. The exact sign-flip test assumes independent openings and exchangeable engine labels within each pair under the null. These exploratory p-values are unadjusted for eighteen comparisons. Related openings and timing noise limit generalization.",
        "", "Caps count draws at 200 additional plies. Flags count time forfeits. Threefold repetitions and fifty-move draws are taken automatically.",
        ""]
    if comparisons: lines+=["## G5 against G4","",*comparisons,"",
            "Each interval resamples two-game opening pairs 20,000 times. An interval describes variation across these 16 openings only. The same openings have been used throughout development.",""]
    def fit(s):
        levels=np.array([1320,1600,1800,2000])
        lo=np.zeros_like(s)
        hi=lo+3500
        for _ in range(40):
            mid=(lo+hi)*.5
            expected=(1/(1+10**((levels-mid[...,None])/400))).mean(-1)
            lo=np.where(expected<s,mid,lo)
            hi=np.where(expected>=s,mid,hi)
        return (lo+hi)*.5
    if len(anchors)==4:
        pair_scores=np.array(anchors).mean(0)
        rating=fit(pair_scores.mean())
        rng=np.random.default_rng(313)
        resampled=rng.choice(pair_scores,(20000,16)).mean(1)
        low,high=np.percentile(fit(resampled),[2.5,97.5])
        lines+=["## Rating calibration","",
            f"Estimated local performance {rating:.0f} Elo. Opening bootstrap 95% interval {low:.0f} to {high:.0f}.",
            "The logistic model fits the total points against Stockfish 17.1 at nominal 1320, 1600, 1800 and 2000. Each bootstrap sample draws 16 opening blocks with replacement, keeping colors and all four opponents together. This interval omits opponent calibration error and systematic time-control effects. It is not a human rating.",
            ""]
    if gate[1]: lines+=[f"Against G4 on the clock, information gain was enabled on {gate[0]:,} of {gate[1]:,} expanded non-root nodes ({gate[0]/gate[1]:.1%}). Terminal leaves count as inactive. G5 inherited {reused:,} visits and ran {simulations:,} new simulations, of which {extensions:,} used an extra ply. Inherited counts can include visits already inherited earlier. There were {hits:,} transposition hits, including {shared:,} visits to shared subtrees. Other hits reused only static estimates.",""]
    lines+=["## Timed simulations per move","",
            "| Comparison | First engine | Second engine |","|---|---|---|",*work,"",
            "Totals include immediate mates. Different game lengths, positions, CPU load and clock use affect these averages. The 0.8 search uses a different unit of work.",""]
    if len(saved) < len(arms) * len(openings):
        lines = [line.replace("unadjusted for eighteen comparisons", "unadjusted for multiple comparisons") for line in lines]
    (destination/"results.md").write_text("\n".join(lines),encoding="utf-8")

if __name__=="__main__": report()
