"""Post-run cross-check independent of the tournament's arm and ledger functions."""
from collections import Counter
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path

OUT=Path(__file__).resolve().parents[3]/'experiments/study04'


def load(name):
    return json.loads((OUT/name).read_text())


def check():
    meta=load('freeze.json')
    book=load('book.json')['test']
    report=load('test-results.json')
    for name,expected in meta['hashes'].items():
        path=OUT.parents[1]/name
        if path.suffix=='.exe' and not path.exists(): continue
        raw=path.read_bytes()
        lf=raw.replace(b'\r\n',b'\n')
        variants=(raw,) if path.suffix in ('.gz','.exe','.f32') else (raw,lf,lf.replace(b'\n',b'\r\n'))
        assert expected in [hashlib.sha256(b).hexdigest() for b in variants],name
    assert hashlib.sha256((OUT/'test.jsonl.gz').read_bytes()).hexdigest()==report['raw_sha256']
    with (OUT/'test.csv').open() as f:
        table=list(csv.DictReader(f))
    games=[]
    for line in (OUT/'test.pgn').read_text().splitlines():
        if line.startswith('[Event '): games.append({})
        if line.startswith('['):
            key,val=line[1:-1].split(' ',1)
            games[-1][key]=val.strip('"')
    assert len(games)==4800 and len(table)==len(book)==2400
    times=[0,0]
    nodes=[0,0]
    wdl=Counter()
    first_white=Counter()
    gaps=Counter()
    dates=[]
    flags=[]
    with gzip.open(OUT/'test.jsonl.gz') as f:
        for i,line in enumerate(f):
            record=json.loads(line)
            dates.append(record['start'])
            assert i==record['i'] and record['scale']==meta['stop_scale']
            assert record['wall_s']-record['awake_s']<=2 and record['start']>=meta['frozen_utc']
            first_white[book[i]['first']]+=1
            points=0
            for side,g in enumerate(record['games']):
                h=games[2*i+side]
                assert h['White' if side==0 else 'Black']=='G8 Experimental'
                assert h['Termination']==g['reason']
                assert int(h['Round'])==2*i+1+int(book[i]['first']!=side)
                white={'0-1':0,'1/2-1/2':.5,'1-0':1}[h['Result']]
                assert white==g['score']
                score=white if side==0 else 1-white
                assert float(table[i][['A_white','A_black'][side]])==score
                wdl[score]+=1
                points+=score
                active=(len(book[i]['line'].split())+side)%2
                for entry in g['trace']:
                    times[active]+=entry[2]
                    nodes[active]+=entry[3]
                    active=1-active
                if g['reason']=='flag': flags.append([i,side,score])
            gaps[abs(int(2*points-2))]+=1
    assert len(dates)==2400 and [wdl[1],wdl[.5],wdl[0]]==report['WDL']
    assert nodes==report['total_nodes'] and abs(times[0]/times[1]-report['time_ratio'])<1e-12
    # Exact tail via two independent binomials: single and double quarter-point gaps.
    n,m=gaps[1],gaps[2]
    tail=0
    for a in range(n+1):
        for b in range(m+1):
            if abs(2*a-n+2*(2*b-m))>=abs(wdl[1]-wdl[0]):
                tail+=math.comb(n,a)*math.comb(m,b)
    p=tail/2**(n+m)
    assert abs(p-report['paired_p'])<1e-12
    assert report['stopping_supported']==(report['score_ci'][0]>.5 and .99<=report['time_ci'][0]<=report['time_ci'][1]<=1.01)
    print('Verified',len(games),'games, exact p',p,'start',min(dates),'end',record['end'])
    print('First White',first_white,'time in ns',times,'flags',flags)


if __name__=='__main__':
    check()
