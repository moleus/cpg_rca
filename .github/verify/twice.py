"""Temporary: makes the clean code in the current folder read the right side of an assignment twice, as the frozen code does."""
from pathlib import Path
p = Path("src/javagraph/values.py"); s = p.read_text()
a = '''        self.visit(right, conditions)
        sources = self.sources(right) | self.returned_by.get(right.id, NOTHING)
'''
assert s.count(a) == 1
p.write_text(s.replace(a, '''        self.visit(right, conditions)
        sources = self.sources(right)
        self.visit(right, conditions)
        sources = sources | self.returned_by.get(right.id, NOTHING)
'''))
