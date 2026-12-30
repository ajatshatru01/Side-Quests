"""Post hoc description of G8's final monitored iteration. No changes to primary tests."""
import gzip
import json
from collections import Counter
from pathlib import Path

OUT=Path(__file__).resolve().parents[3]/'experiments/study04'
counts=Counter()
nodes=0
tail_nodes=0
with gzip.open(OUT/'test.jsonl.gz') as stream:
    for line in stream:
        r=json.loads(line)
        for g in r['games']:
            for e in g['trace']:
                if len(e)!=34: continue
                counts['monitored']+=1
                flag,depth,finished,deadline,pred,h,delta,js,stable,switches=e[24:]
                if depth!=e[23] or depth<4 or e[6]<10 or finished<=0:
                    counts['excluded']+=1
                    continue
                counts['comparable']+=1
                nodes+=e[3]
                tail_nodes+=e[3]-int(finished)
                counts['below_training']+=int(finished<1000)
                counts['above_training']+=int(finished>50000)
                under=deadline<e[6]//2
                over=deadline>e[6]//2
                counts['lower' if under else 'higher' if over else 'same']+=1
                counts['breaks']+=int(flag)
                counts['soft_break_before_half_wall']+=int(flag and e[2]/1e6 < e[6]//2)
                counts['unfinished_tail']+=int(e[3]>finished)
assert counts['monitored']==json.loads((OUT/'test-results.json').read_text())['monitored']
report=dict(counts=counts,observed_nodes=nodes,tail_nodes=tail_nodes,tail_share=tail_nodes/nodes)
print(report)
(OUT/'diagnostics.json').write_text(json.dumps(report,indent=2)+'\n')
