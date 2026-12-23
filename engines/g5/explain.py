"""Inspect G5's choices for a given FEN. No external engine involved."""
from native import *
import sys
def explain(b,budget=512):
    w=load()
    out=np.empty(3,np.float32)
    lib.side_outputs.argtypes=[ctypes.c_char_p,P,P]
    lib.side_outputs(b.fen().encode(),w[48881:].ctypes.data,out.ctypes.data)
    print(b)
    print(b.fen())
    core=run(b,w,128,1)[1][0]
    print(f'G4 value {core:+.4f}    Independent values {out[0]:+.4f}, {out[1]:+.4f}    Risk {out[2]:.2%}')
    for mode,flag in [('G5',0),('Exploration bonus off',4),('Graph exchange evaluator off',64)]:
        best,s,c,n,p=run(b,w,flag,budget)
        if not best: print('Terminal position');return
        print(f'{mode}   {b.san(best)}   V={s[0]:+.4f}   H={s[2]:.4f}   I={s[10]:.6f} bits   TT={int(s[12])}   shared={int(s[13])}')
        print('Move        Prior    Visits   Exchange cp')
        for i in np.argsort(-n):
            m=decode(int(c[i]))
            if not m in list(b.legal_moves):raise ValueError(m)
            cp=str(lib.exchange(b.fen().encode(),m.uci().encode())) if b.is_capture(m) else '-'
            if n[i] or b.is_capture(m):
                print(f'{b.san(m):10} {p[i]:7.2%} {int(n[i]):8} {cp:>12}')
if __name__=='__main__':
    b=chess.Board(sys.argv[1]) if len(sys.argv)>1 else chess.Board()
    if len(sys.argv)==1:
        for m in 'e4 e5 Nf3 Nc6 Bc4 Bc5'.split(): b.push_san(m)
    explain(b,int(sys.argv[2]) if len(sys.argv)>2 else 512)
