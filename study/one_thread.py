"""Keep only the lines written by the request thread. usage: one_thread.py <traces.tsv> <out.tsv>"""
import sys

with open(sys.argv[1], encoding="utf-8") as src, open(sys.argv[2], "w", encoding="utf-8") as out:
    for line in src:
        head, events = line.rstrip("\n").rsplit("\t", 1)
        kept = [e for e in events.split("\x02") if e and e.split("\x03")[3] == "0"]
        out.write(head + "\t" + "\x02".join(kept) + "\n")
