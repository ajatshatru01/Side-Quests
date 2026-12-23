from pathlib import Path
import ctypes as ct,json,statistics
lib=ct.CDLL(str(Path('graphbench.dll').resolve()))
lib.init3()
lib.measure.restype=ct.c_double
lib.measure.argtypes=[ct.c_char_p,ct.c_int,ct.c_int,ct.POINTER(ct.c_ulonglong)]
rows=json.loads(Path('../../experiments/validation.json').read_text())
boards=[r[1] for r in rows ][::5]
times=[[],[]]
for i,fen in enumerate(boards):
    checks=[]
    for j in (i%2,1-i%2):
        c=ct.c_ulonglong()
        t=lib.measure(fen.encode(),j,32,ct.byref(c))
        assert t>0
        times[j].append(t)
        checks.append(c.value)
    assert checks[0]==checks[1]
a,b=map(statistics.median,times)
result=dict(boards=len(boards),full_ns=a,incremental_ns=b,ratio=a/b)
print(result)
Path('graphbench.json').write_text(json.dumps(result,indent=2))
