"""Secondary spending-only comparison. Neither player uses the current H."""
import json
import random
from allocation import OUT, BOOK, arena, pool, play

def neutral(theta):
    order,_,gain,risk = theta
    return original_config([order,0,gain,risk])

original_config = arena.config

# New processes use a neutral entropy coefficient on the unmodified side.
# The intervention side uses the same frozen constant as in the primary study.
def pair(i):
    params = json.loads((OUT/'controls.json').read_text())
    games = [None,None]
    # Override the config factory only within this worker. THETA must stay
    # unchanged because substitute() uses its coefficient to encode the offset.
    arena.config = neutral
    try:
        for j in (i%2,1-i%2):
            games[j] = play(BOOK[i],'constant',1-j,i,params)
    finally:
        arena.config = original_config
    return dict(i=i,arm='spend',games=games,points=1+games[0]['score']-games[1]['score'])


if __name__=='__main__':
    indices = list(range(520))
    random.Random(7069).shuffle(indices)
    with pool() as workers, (OUT/'spend.jsonl').open('x') as out:
        for n,row in enumerate(workers.map(pair,indices),1):
            print(json.dumps(row,separators=(',',':')),file=out,flush=True)
            if n%50==0:
                print(n,flush=True)
