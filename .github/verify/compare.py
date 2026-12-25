import sys,glob,os,numpy as np,collections
a,b=sys.argv[1:3]
pair={"t":"text","u":"failing_method","s":"form","y":"is_cause","hard":"is_hard","size":"letters","far":"steps","production":"in_production","p_10":"logs_10","p_30":"logs_30","l_10":"calls_to_logs_10","l_30":"calls_to_logs_30",
 "g_all":"distance_all","g_logs10":"distance_10","g_logs30":"distance_30","in_logs10":"in_kept_10","in_logs30":"in_kept_30","in_lines10":"in_no_absent_10","in_lines30":"in_no_absent_30"}
bad=collections.Counter(); n=0
for f in sorted(glob.glob(a+"/**/*.npz",recursive=True)):
    name=os.path.basename(f); g=glob.glob(b+"/**/"+name,recursive=True)
    if not g: bad["missing"]+=1; continue
    x,y=np.load(f),np.load(g[0]); n+=1
    for o,w in pair.items():
        if x[o].shape!=y[w].shape: bad[w+" shape"]+=1; print(name,w,x[o].shape,y[w].shape); continue
        d=x[o]!=y[w]
        if d.any():
            bad[w]+=1
            if bad[w]<4: print(name,w,"cells",int(d.sum()),"max",float(np.abs(np.asarray(x[o],float)-np.asarray(y[w],float)).max()), "columns" , np.unique(np.argwhere(d)[:,1]).tolist() if d.ndim==2 else "")
print(n,"bugs; tables that differ:",dict(bad) or "none")
sys.exit(bool(bad) or not n)
