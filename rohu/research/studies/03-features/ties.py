"""Post hoc sensitivity. Average over all uniform tie breaks at the cutoff."""
import json
import numpy as np
from analyze import load_data,read,PRIMARY
from models import OUT,arrays,predict,features,gain

rows,_=load_data()
x=np.array([features(r) for r in rows],np.float32)
y=np.array([gain(r) for r in rows]).reshape(-1,16)
weights=read('models.json')
effects={}
for name in ['B','BCN','BCNH']:
    p=predict(arrays(weights[name]),x).reshape(-1,16)
    cut=np.sort(p,axis=1)[:,7:8]
    above=p>cut
    equal=p==cut
    q=above+equal*((8-above.sum(axis=1,keepdims=True))/equal.sum(axis=1,keepdims=True))
    np.testing.assert_allclose(q.sum(axis=1),8)
    effects[name]=(q*y).mean(axis=1)
result={a+'-'+b:float((effects[a]-effects[b]).mean()) for a,b in PRIMARY}
(OUT/'ties.json').write_text(json.dumps(result,indent=2))
print(result)
