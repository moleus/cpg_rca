import java.util.*;

/** In-memory controls independent of project programs. Forward enumeration uses a stack. */
final class AlternativeControls {
    static int checks;
    static void require(boolean valid) {
        ++checks;
        if(!valid)throw new AssertionError(checks);
    }
    static void edge(Whole.Edges adj,int from,int to,String rel) {
        adj.add(to,from,rel);
    }
    static int[] find(Whole.Edges adj,int n,int from,int root,boolean values,boolean consistent) {
        var w=new Alternatives.Walk(adj,n,List.of(root),values,consistent);
        for(int i=0;i<w.tail;i++) if(w.queue[i]>>1==from)
            return w.describe(adj,w.queue[i],null);
        return new int[]{-1,0};
    }
    record Link(int to,String rel,int site) {}
    static int brute(List<List<Link>> arcs,int v,int root,List<Integer> pending,boolean values) {
        if(v==root)return 0;
        int best=-1;
        for(var e:arcs.get(v)) {
            if(values && e.rel.equals("receiver"))continue;
            var next=new ArrayList<>(pending);
            switch(e.rel) {
                case "store","load" -> next.clear();
                case "argument" -> next.add(e.site);
                case "return" -> {
                    if(!next.isEmpty() && next.removeLast()!=e.to)continue;
                }
            }
            int depth=brute(arcs,e.to,root,next,values);
            if(depth>=0 && (best<0 || depth+1<best))best=depth+1;
        }
        return best;
    }
    static void compare() {
        var rng=new Random(87311);
        int n=12;
        String[] kinds={"operand","argument","return","store","load","receiver"};
        for(int t=0;t<512;t++) {
            var arcs=new ArrayList<List<Link>>();
            var rev=new Whole.Edges();
            for(int i=0;i<n;i++)arcs.add(new ArrayList<>());
            for(int i=1;i<n;i++)for(int j=i+1;j<n;j++)if(rng.nextInt(5)==0) {
                String kind=kinds[rng.nextInt(kinds.length)];
                int site=0;
                if(kind.equals("argument")) {
                    site=i+1+rng.nextInt(n-i-1);
                    arcs.get(i).add(new Link(site,"operand",0));
                    edge(rev,i,site,"operand");
                }
                arcs.get(i).add(new Link(j,kind,site));
                edge(rev,i,j,kind);
            }
            for(boolean value:List.of(true,false))for(int i=1;i<n-1;i++)
                require(find(rev,n,i,n-1,value,true)[0]==brute(arcs,i,n-1,List.of(),value));
        }
    }

    public static void main(String[] args) {
        var g=new Whole.Edges();
        edge(g,2,1,"return");edge(g,4,2,"argument");edge(g,4,5,"operand");
        require(!Alternatives.operand(g,4,1));
        require(!Alternatives.operand(g,3,5));
        require(Alternatives.operand(g,4,5));
        require(find(g,6,4,1,true,false)[0]==2);
        require(find(g,6,4,1,true,false)[1]==4);
        require(find(g,6,4,1,true,true)[0]==-1);
        edge(g,2,3,"store");edge(g,3,2,"load");
        require(Arrays.equals(find(g,6,4,1,true,true),new int[]{4,11}));
        edge(g,4,1,"receiver");
        require(find(g,6,4,1,false,true)[0]==1);
        require(find(g,6,4,1,true,true)[0]==4);
        edge(g,4,1,"operand");
        require(find(g,6,4,1,true,true)[0]==1);
        var chain=new Whole.Edges();
        for(int i=1;i<=80;i++)edge(chain,i+1,i,"operand");
        require(find(chain,82,81,1,true,true)[0]==80);
        edge(chain,81,1,"voidReceiver");edge(chain,81,1,"indexedBuffer");
        require(find(chain,82,81,1,false,true)[0]==80);
        compare();
        System.out.println("Passed "+checks+" checks including 10240 independent forward searches.");
    }
}
