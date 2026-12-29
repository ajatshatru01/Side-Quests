import json
from label import OUT
import allocation_book as book

old = book.arena.BOOK
exclude = old['tune']+old['test']+json.loads((book.OUT/'openings.json').read_text())['test']
suite = book.generate(70400,[('test',book.ROOTS,520)],exclude)
with (OUT/'openings.json').open('x') as f:
    json.dump(dict(roots=book.ROOTS,**suite),f,indent=2)
