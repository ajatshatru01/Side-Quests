"""Static forest plot for the archived research report."""
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[2]/'experiments/g6-joint'
LABELS = [
    ('classic','Classical core','350 ms + 4 ms'),
    ('entropy','Same engine, entropy off','350 ms + 4 ms'),
    ('fixed','Classical core','6,000 nodes per move'),
    ('uci_all','Original 0.8','Python Joint · 1 s + 15 ms'),
    ('native','Original 0.8','Native Joint · 1 s + 15 ms'),
]


def plot(results):
    limit = max(50,10*math.ceil(max(abs(x) for key,_,_ in LABELS for x in results[key]['elo_ci'])/10))
    def x(elo):
        return 479+196*limit**-1*elo
    elements = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 462" role="img" aria-labelledby="heading">',
                '<title id="heading">Rohu G6 Joint Elo differences and paired 95% intervals</title>',
                '<rect width="960" height="462" fill="#fafbf9"/>',
                '<g font-family="Segoe UI, Arial, sans-serif" fill="#183039">']
    def label(a,b,value,size=16,anchor='start',color='#183039',weight=400):
        elements.append(f'<text x="{a}" y="{b}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{escape(value)}</text>')
    label(28,36,'Rohu G6 Joint  /  Relative Elo',24,weight=600)
    label(28,63,'1,040 games per row  ·  95% intervals from resampling 520 opening pairs',16)
    label(28,104,'Opponent',16,weight=600)
    label(925,104,'Elo difference  [95% CI]',16,'end',weight=600)
    for tick in [-limit,-limit/2,0,limit/2,limit]:
        color = '#718183' if tick==0 else '#d8e0de'
        elements.append(f'<path d="M{x(tick)} 115V427" stroke="{color}" stroke-width="1.5"/>')
        label(x(tick),104,f'{tick:+g}' if tick else '0',15,'middle')
    for i,(key,opponent,budget) in enumerate(LABELS):
        result = results[key]
        assert result['games']==1040
        lo,hi = result['elo_ci']
        c = '#00785d' if lo>0 else '#b94038' if hi<0 else '#465f78'
        y = 148+62*i
        label(28,y-3,opponent,17,weight=600)
        label(28,y+17,budget,15,color='#4d656c')
        elements.extend([f'<path d="M{x(lo)} {y}H{x(hi)}" stroke="{c}" stroke-width="4"/>',
                         f'<path d="M{x(lo)} {y-7}v14 M{x(hi)} {y-7}v14" stroke="{c}" stroke-width="2"/>',
                         f'<circle cx="{x(result["elo"])}" cy="{y}" r="7" fill="{c}"/>'])
        label(925,y+6,f'{result["elo"]:+.1f}   [{lo:+.1f}, {hi:+.1f}]',17,'end',c,600)
    label(479,448,'← Opponent stronger                    Joint stronger →',15,'middle')
    elements.append('</g></svg>')
    (OUT/'elo.svg').write_text('\n'.join(elements),encoding='utf8')


if __name__=='__main__':
    plot(json.loads((OUT/'results.json').read_text()))
