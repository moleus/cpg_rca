import sys, os
from pathlib import Path
sys.path.insert(0, os.getcwd())
from benchmarks.defects4j import experiment as e
from src.javagraph import ranking
Path("out").mkdir(exist_ok=True)
for seeds, rounds in (((1,), 200), ((2,), 200), ((3,), 200), ((1,), 100)):
    ranking.SEEDS, ranking.ROUNDS = seeds, rounds
    print("seeds", seeds, "rounds", rounds)
    e.rank("tables", "ranks", "text+logs10+graph")
for rounds in (200, 100):
    ranking.SEEDS, ranking.ROUNDS, e.TRAINED = (1,), rounds, Path(f"out/model-{rounds}.txt")
    e.save_model("tables")
    print(rounds, Path(f"out/model-{rounds}.txt").stat().st_size)
