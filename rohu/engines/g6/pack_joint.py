"""Pack the verified Joint weights as exact C++ float literals for standalone play."""
import json
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parent
weights = np.fromfile(root/'joint.f32',np.float32)
assert weights.size==96227 and np.isfinite(weights).all()
assert weights[48205:48881].min()>0 and weights[48881]>0 and weights[48883]>0
settings = json.loads((root.parents[1]/'experiments/g6-joint/tuned.json').read_text())
cache = root/'cache'
cache.mkdir(exist_ok=True)
with (cache/'joint_weights.hpp').open('w') as out:
    print('static constexpr float weights[] = {',file=out)
    for i in range(0,len(weights),8):
        print(','.join(float(x).hex()+'f' for x in weights[i:i+8])+',',file=out)
    print('};',file=out)
    for name in ('Order','Entropy','Gain','Risk'):
        print(f'static constexpr int default{name} = {int(settings[name])};',file=out)
