"""Generate two deterministic datasets, with known duplicates and expected counts."""
from pathlib import Path


def chain(n=10000):
    yield "digraph itinerary {"
    for i in range(n):
        yield rf'  "{i}" [label="Этап \"{i}\" \\ 地図" zone="{i % 7}"];'
    for i in range(0, n, 25):
        yield f'  "{i}" [label="Повтор {i}" color="blue"];'
    for i in range(n-1):
        yield f'  "{i}" -> "{i+1}" [label="walk" minutes="{1+i%19}"];'
    yield "}"


def grid(side=64):
    yield "digraph routes {"
    for row in range(side):
        yield f"  # row {row}"
        for col in range(side):
            node = row*side + col
            yield f'  n{node} [label="Station #{node} // 北"];'
            for step, dr, dc in [("N", -1, 0), ("S", 1, 0), ("E", 0, 1), ("W", 0, -1)]:
                other = ((row+dr)%side)*side + (col+dc)%side
                yield f'  n{node} -> n{other} [label="{step}"];'
            if col % 8 == 0:
                yield f'  /* parallel */ n{node} -> n{node+1} [label="E express"]; // same pair'
    yield "}"


if __name__ == "__main__":
    for generate in chain, grid:
        Path(generate.__name__+".dot").write_text("\n".join(generate())+"\n", encoding="utf-8")
