"""Secondary verification of provenance, legal moves, predictions and paired ledger."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import chess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT/'experiments/study03'


def score(trees,x):
    total=trees[0]
    for tree in trees[1:]:
        i=0
        while True:
            j,bound,left,right,y=tree[i]
            if i==left==right:
                total+=y
                break
            i=left if x[j]<=bound else right
    return total


def main():
    missing=[]
    freeze=json.loads((OUT/'freeze.json').read_text())
    for name,digest in freeze['hashes'].items():
        p=ROOT/name
        if not p.exists():
            missing.append(name)
            continue
        raw=p.read_bytes()
        choices=[raw]
        if p.suffix in ('.md','.json','.py','.jsonl'):
            lf=raw.replace(b'\r\n',b'\n')
            choices.extend([lf,lf.replace(b'\n',b'\r\n')])
        assert any(hashlib.sha256(data).hexdigest()==digest for data in choices),name
    models=json.loads((OUT/'models.json').read_text())
    summary=json.loads((OUT/'results.json').read_text())
    starts=json.loads((OUT/'starts.json').read_text())
    origins=json.loads((OUT.parent/'study02/book.json').read_text())['test']
    pairs=list(csv.DictReader((OUT/'paired.csv').open()))
    assert len(starts)==len(pairs)==summary['groups']
    matched=set()
    valid={s['i']:set(s['fens']) for s in starts}
    with gzip.open(OUT.parent/'study02/test.jsonl.gz') as f:
        for line in f:
            r=json.loads(line)
            i=r['i']
            if i not in valid: continue
            for game in r['games']:
                b=chess.Board()
                for move in origins[i]['line'].split(): b.push_uci(move)
                for ply,entry in enumerate(game['trace'][:100]):
                    if ply>=6: valid[i].discard(b.fen())
                    b.push_uci(entry[0])
            assert not valid[i]
            matched.add(i)
    assert matched==set(valid)
    with gzip.open(OUT/'outcomes.jsonl.gz') as f:
        rows=list(map(json.loads,f))
    assert len(rows)==16*len(pairs)==freeze['positions']
    all_nodes={k:0 for k in summary['arms']}
    for idx,item in enumerate(pairs):
        source=starts[idx]
        block=rows[idx*16:idx*16+16]
        assert [r['fen'] for r in block]==source['fens']
        assert int(item['opening'])==source['i']
        assert int(item['family'])==source['family']==origins[source['i']]['family']
        gains=[]
        inputs=[]
        for r in block:
            b=chess.Board(r['fen'])
            assert b.is_valid() and b.legal_moves.count()==r['x'][1]>1
            assert r['group']==source['i'] and r['nodes'][0]>0 and r['nodes'][1]>0
            for move in r['moves']: b.parse_uci(move)
            cp=r['cp']
            assert bool(cp)==(r['moves'][0]!=r['moves'][1])
            gains.append(50*(math.tanh(cp[1]/400)-math.tanh(cp[0]/400)) if cp else 0)
            counts=[len(b.pieces(piece,side)) for side in [b.turn,not b.turn] for piece in range(1,6)]
            diff=sum(n*w for n,w in zip(counts,[1,3,3,5,9,-1,-3,-3,-5,-9]))
            inputs.append(r['x']+[abs(r['x'][9])]+counts+[abs(diff),diff])
        assert abs(float(item['random'])-sum(gains)/32)<1e-10
        for name in all_nodes:
            if name=='G6': p=[r['g6'] for r in block]
            elif name=='entropy': p=[x[11] for x in inputs]
            else: p=[score(models[name],x) for x in inputs]
            selected=set(sorted(range(16),key=lambda j:p[j])[-8:])
            assert abs(float(item[name])-sum(gains[j] for j in selected)/16)<1e-10
            all_nodes[name]+=sum(r['nodes'][int(j in selected)] for j,r in enumerate(block))
    for name,nodes in all_nodes.items():
        assert nodes==summary['arms'][name]['actual_nodes']
        assert abs(sum(float(p[name]) for p in pairs)/len(pairs)-summary['arms'][name]['gain'])<1e-10
    print('Verified',len(rows),'boards and',len(all_nodes)*len(pairs),'allocations. Missing freeze inputs:',missing)
    if '--repeat' in sys.argv:
        sys.path.insert(0,str(ROOT/'engines/g7'))
        from label import collect
        sample=random.Random(330403).sample(rows,128)
        jobs=[(r['group'],r['fen'],5000,'study03') for r in sample]
        repeats=list(collect(jobs,1))
        assert repeats==sample
        print('Replayed 128 labels including',sum(bool(r['cp']) for r in sample),'changed moves.')


if __name__=='__main__':
    main()
