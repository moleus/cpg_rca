import sys,glob,os,numpy as np,collections
# old tables against old tables of a variant: python compare_old.py A B
a,b=sys.argv[1:3]
bad=collections.Counter(); far=collections.Counter(); n=0; names=set()
for f in sorted(glob.glob(a+"/**/*.npz",recursive=True)):
    name=os.path.basename(f); x,y=np.load(f),np.load(b+"/"+name); n+=1
    for o in x.files:
        if x[o].shape!=y[o].shape: bad[o+" shape"]+=1; names.add(name); print(name,o,x[o].shape,y[o].shape); continue
        d=x[o]!=y[o]
        if not d.any(): continue
        if o.startswith("g_") and np.minimum(x[o],y[o])[:,:4][d[:,:4]].min(initial=99)>=40: far[o]+=1; continue
        bad[o]+=1; names.add(name)
        if bad[o]<4: print(name,o,"cells",int(d.sum()),"max",float(np.abs(np.asarray(x[o],float)-np.asarray(y[o],float)).max()))
print(n,"bugs;",len(names),"differ:",dict(bad) or "none","; only beyond the limit:",dict(far),sorted(names)[:12])
