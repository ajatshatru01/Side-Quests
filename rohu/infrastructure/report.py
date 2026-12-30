"""Pentanomial generalized sequential probability ratio and local reports."""
import math
from html import escape
from pathlib import Path
from arena import save

X = (0, .25, .5, .75, 1)
BOUND = math.log(19)


def elo(p):
    if p <= 0 or p >= 1:
        return '-inf' if p <= 0 else '+inf'
    return f'{400*math.log10(p/(1-p)):+.1f}'


def likelihood(counts, rating):
    mu = 1/(1+10**(-rating/400))
    delta = [x-mu for x in X]
    weights = [n+.001 for n in counts]
    lo, hi = -1/(1-mu), 1/mu
    for _ in range(48):
        t = (lo+hi)/2
        if sum(n*d/(1+t*d) for n,d in zip(weights, delta)) > 0:
            lo = t
        else:
            hi = t
    return -sum(n*math.log1p(t*d) for n,d in zip(weights, delta))


class Stats:
    def __init__(self):
        self.bins = [0]*5
        self.wdl = [0]*3
        self.flags = [0, 0]
        self.ns = [0, 0]
        self.nodes = [0, 0]
        self.exact = [0, 0]
        self.moves = [0, 0]
        self.reasons = {}
        self.trend = []

    def add(self, row, games):
        points = 0
        for game in games:
            arm = game['white']
            score = game['score'] if arm == 0 else 1-game['score']
            points += int(2*score)
            self.wdl[2-int(2*score)] += 1
            why = game['reason']
            self.reasons[why] = self.reasons.get(why, 0)+1
            if why == 'FLAG':
                self.flags[int(score)] += 1
            first = arm ^ (len(row['line'].split()) % 2)
            for i, (_, ns, nodes, _, exact) in enumerate(game['moves']):
                who = first ^ (i%2)
                self.ns[who] += ns
                self.nodes[who] += nodes
                self.exact[who] += exact
                self.moves[who] += 1
        self.bins[points] += 1
        self.trend.append((self.wdl[0]+self.wdl[1]/2)/sum(self.wdl))

    def summarize(self, plan, seconds):
        n = len(self.trend)
        p = self.trend[-1]
        llr = likelihood(self.bins, plan['h1'])-likelihood(self.bins, 0)
        state = 'running'
        if sum(self.flags) >= 3 and sum(self.flags) > .01*n*2:
            state = 'invalid - excessive clock losses'
        elif plan['sprt'] and n >= 20 and abs(llr) >= BOUND:
            state = 'H1 boundary' if llr > 0 else 'H0 boundary'
        elif n*2 == plan['games']:
            state = 'inconclusive at cap' if plan['sprt'] else 'fixed sample complete'
        interval = 'unavailable'
        if n >= 2 and max(self.bins) < n:
            se = math.sqrt(sum(k*(x-p)**2 for k,x in zip(self.bins,X))/(n*(n-1)))
            interval = f'{elo(p-1.96*se)} to {elo(p+1.96*se)}'
        invalid = state.startswith('invalid')
        return dict(state=state, games=n*2, target=plan['games'], seconds=round(seconds,3),
                    gpm=round(120*n/max(.001,seconds),2), wdl=self.wdl, bins=self.bins,
                    score=round(p,6), elo='withheld' if invalid else elo(p), descriptive95='withheld' if invalid else interval, llr=llr,
                    flags=self.flags, reasons=self.reasons, reported_nodes=self.nodes,
                    moves=self.moves, totalnodes_lines=self.exact,
                    clock_seconds=[round(x/1e9,3) for x in self.ns])


def render(folder, plan, stats, d):
    save(folder/'status.json', d)
    running = d['state']=='running'
    eta = (d['target']-d['games'])/max(.01,d['gpm']) if running else 0
    a,b = [Path(x).stem for x in plan['config']['paths'][1:]]
    c = plan['config']
    tc = f"{c['nodes']} nodes" if c['nodes'] else f"{c['base']} + {c['inc']} ms"
    title = f"{folder.name} / {a} vs {b}"
    warning = 'Clock losses present. Repeat with lower concurrency before drawing conclusions.' if sum(d['flags']) else ''
    rows = [
        ('Games', f"{d['games']} / {d['target']}"), ('A wins / draws / losses', ' / '.join(map(str,d['wdl']))),
        ('A score', f"{100*d['score']:.2f}%"), ('Relative Elo', d['elo']),
        ('Descriptive 95% Elo range', d['descriptive95']), ('Games / min', d['gpm']),
        ('Elapsed seconds', d['seconds']), ('ETA to cap (min)', f'{eta:.2f}'),
        ('Flags A / B', d['flags']), ('Clock seconds A / B', d['clock_seconds']),
        ('Reported nodes A / B', d['reported_nodes']), ('Total-node messages A / B', d['totalnodes_lines']),
        ('Moves A / B', d['moves']), ('Pair bins', d['bins']),
        ('LLR / bounds' if plan['sprt'] else 'LLR (diagnostic)', f"{d['llr']:.3f} / +/-{BOUND:.3f}"),
        ('Terminations', d['reasons'])]
    note = (f"{plan['profile']} | {tc} | {plan['jobs']} workers | "
            f"0 vs +{plan['h1']} Elo | {d['state']}")
    caveat = ('Pair-based normal range, descriptive only under sequential stopping or correlated openings. '
              'Reported nodes can omit partial searches. Pilot and reused openings are exploratory.')
    points = ' '.join(f'{i*800/max(1,len(stats.trend)-1):.1f},{160*(1-p):.2f}' for i,p in enumerate(stats.trend))
    cards = ''.join(f'<div>{label}<strong>{escape(str(value))}</strong></div>' for label,value in rows)
    refresh = '<meta http-equiv="refresh" content="3">' if running else ''
    html = f"""<!doctype html><meta charset="utf-8">{refresh}<title>{escape(title)}</title>
<style>body{{background:#101b24;color:#bacad4;font:16px system-ui;margin:4% auto;width:90%;max-width:1060px}}
h1,strong{{color:#f2fbff}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}}
div{{background:#1d303e;padding:16px;border-radius:8px}}strong{{display:block;font-size:21px;overflow-wrap:anywhere}}
progress,svg{{width:100%;accent-color:#47d5bc}}b{{color:#ffc976}}small{{color:#47d5bc}}</style>
<small>ROHU / RESEARCH LAB</small><h1>{escape(title)}</h1>{note}
<p><progress value="{d['games']}" max="{d['target']}"></progress></p><b>{warning}</b>
<main>{cards}</main><p>Running score for A / reference line at 50%</p>
<svg viewBox="0 0 800 160"><path d="M0 80H800" stroke="#668392" stroke-dasharray="4"/>
<polyline points="{points}" fill="none" stroke="#47d5bc" stroke-width="2"/></svg>
<p>{caveat}</p><a style="color:#47d5bc" href="plan.json">Frozen settings and openings</a>"""
    tmp = folder/'live.tmp'
    tmp.write_text(html, encoding='utf8')
    tmp.replace(folder/'live.html')
    if not running:
        md = [f'# {title}', '', note, '', warning, '', '| Metric | Value |', '|---|---|']
        md.extend(f'| {k} | {v} |' for k,v in rows)
        (folder/'report.md').write_text('\n'.join(md+['', caveat, '']), encoding='utf8')

