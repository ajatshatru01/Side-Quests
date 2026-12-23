"""Write portable game records after verifying results."""
import chess.pgn
from matches import arms, openings, records
from report import audit

saved, destination = records()
with (destination/"games.pgn").open("w",encoding="utf-8") as f:
    for arm,settings in arms.items():
        if not any(k[0]==arm for k in saved): continue
        for i,(name,*opening) in enumerate(openings):
            r=saved[arm,name]
            for j,g in enumerate(r["games"]):
                score=audit(g,opening,settings[-1])
                game=chess.pgn.Game()
                labels=[]
                for model,flag in (settings[:2],settings[2:4]):
                    if model=='g5':
                        labels.append('Rohu G5'+{0:'',4:' bonus off',32:' rebuild',64:' SEE off',128:' independent models off',256:' risk off',512:' transpositions off',1024:' risk only'}[flag])
                    elif model.startswith('sf'): labels.append('Stockfish 17.1 '+model[2:])
                    else:labels.append(dict(G4='Rohu G4',classical='Rohu 0.8',frozen='G5 with G4 weights')[model])
                if not g['white']:labels.reverse()
                result=score if g['white'] else 1-score
                game.headers.update(Event='Rohu G5 '+arm,Round=f'{i+1}.{j+1}',White=labels[0],Black=labels[1],Opening=name,
                    Result={1:'1-0',0:'0-1',.5:'1/2-1/2'}[result],Termination=g['reason'])
                if r['clock']:game.headers['TimeControl']='+'.join(map(str,r['clock']))
                else:game.headers['Budget']='48 simulations per move'
                node=game
                for m in g['moves']:node=node.add_variation(chess.Move.from_uci(m))
                print(game,file=f,end='\n\n')
                if arm=='baseline' and score==1:
                    print(name,labels,len(g['moves']))
                    (destination/f'win-vs-08-{i}-{j}.pgn').write_text(str(game)+'\n',encoding='utf-8')
with (destination/'games.pgn').open(encoding='utf-8') as f:
    for i in range(len(saved)*2):
        game=chess.pgn.read_game(f)
        assert game and not game.errors
    assert chess.pgn.read_game(f) is None
print(i+1,'games verified')
