"""Pack immutable G4 backbone and independently trained G5 models."""
from pathlib import Path
import numpy as np
from native import BLOCK,SIZE
def read(p,n):
    w=np.fromfile(p,np.float32)
    assert w.size==n and np.isfinite(w).all()
    return w
w=np.concatenate([read('../g4/g4.bin',48881)]+[read(k+'.bin',BLOCK) for k in ['510','511','risk']])
assert len(w)==SIZE
w.tofile('g5.bin')
