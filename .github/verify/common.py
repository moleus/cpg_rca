import os, sys, glob, pickle, zipfile
N=os.getcwd()
R=N+"/old/research"
sys.path[:0]=[N, R+"/flow", R+"/scale"]
sys.setrecursionlimit(20000)
ZIPS=sorted(glob.glob("packs/*.zip"))
STATE="/tmp/flowbench"
def blobs():
    """sha -> (source, old parsed) for all cached files"""
    where={}
    for z in ZIPS:
        for n in zipfile.ZipFile(z).namelist():
            if n.startswith("blobs/"): where.setdefault(n[6:],z)
    opened={z:zipfile.ZipFile(z) for z in ZIPS}
    for f in sorted(glob.glob(STATE+"/parsed/*/*")):
        sha=os.path.basename(f)
        yield sha, opened[where[sha]].read("blobs/"+sha), pickle.load(open(f,"rb"))
