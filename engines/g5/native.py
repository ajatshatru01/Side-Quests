import ctypes
from pathlib import Path
import chess,numpy as np
ROOT=Path(__file__).resolve().parent
lib=ctypes.CDLL(str(ROOT/'rohu5.dll'))
lib.init3()
P=ctypes.c_void_p
I=ctypes.c_int
lib.create_tree.restype=P
lib.destroy_tree.argtypes=[P]
lib.destroy_tree.restype=None
class Tree:
    def __init__(self):
        self.ptr=lib.create_tree()
        self.model=None
    def __del__(self):
        if self.ptr: lib.destroy_tree(self.ptr)
lib.run5.argtypes=[P,ctypes.c_char_p,ctypes.c_char_p,P,I,I,ctypes.c_double,I,P,P,P,P]
BLOCK=769*64+65*32+33
SIZE=48881+3*BLOCK
def load(name='g5'):
    if name!='g5':raise ValueError(name)
    a=np.fromfile(ROOT/'g5.bin',np.float32)
    if len(a)!=SIZE or not np.isfinite(a).all() or np.min(a[48205:48881])<=0:
        raise ValueError("invalid network")
    a.flags.writeable=False
    return a
def decode(code):
    return chess.Move(code%64,code//64%64,code//4096 or None)
def run(b,w,flags=0,nodes=48,seconds=-1,depth=96,history=True,tree=None):
    if w.dtype!=np.float32 or w.shape!=(SIZE,) or not w.flags.c_contiguous:
        raise ValueError("Invalid G5 weight buffer")
    stats=np.zeros(15,np.float32)
    codes=np.zeros(256,np.int32)
    n=np.zeros(256,np.float32)
    p=np.zeros(256,np.float32)
    start=b.root() if history else b
    moves=' '.join(m.uci() for m in b.move_stack) if history else ''
    if tree is not None: tree.model=w
    result=lib.run5(tree.ptr if tree is not None else None,start.fen(en_passant='fen').encode(),moves.encode(),w.ctypes.data,flags,max(1,min(nodes,1000000)),seconds,max(1,min(depth,128)),stats.ctypes.data,codes.ctypes.data,n.ctypes.data,p.ctypes.data)
    if result<0: raise ValueError(b.fen())
    k=int(stats[8])
    return decode(result) if result else chess.Move.null(),stats,codes[:k],n[:k],p[:k]
