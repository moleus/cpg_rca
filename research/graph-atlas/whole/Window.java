import java.util.*;

/** Independently restrict logging methods while keeping the observed stack fixed. */
final class Window {
    static void run(Whole g) {
        long count=g.totals.get("visited_receiver");
        var logs=new ArrayList<>(g.logRoots);
        var frames=new ArrayList<>(g.frameRoots);
        Map<String,List<Whole.Key>> sets=new TreeMap<>();
        for(String v:List.of("template","first","error","prefix","uncut","empty"))
            sets.put(v,new ArrayList<>());
        for(String row:g.observed) {
            int stop=row.indexOf('|');
            sets.get(row.substring(0,stop)).add(Whole.Key.parse(row.substring(stop+1)));
        }
        for(var e:sets.entrySet()) {
            String name=e.getKey();
            var keys=e.getValue();
            if(keys.size()>6)throw new IllegalStateException();
            g.logRoots.clear();
            for(int node:logs){
                var k=g.methods.get(g.nodes.get(node).owner()).key;
                for(var test:keys) {
                    if(test.contains(k.path(),k.lo(),k.name(),k.lo())) {
                        g.logRoots.add(node);
                        break;
                    }
                }
            }
            for(int j=0;j<=1;j++){
                if(name.equals("empty")&&j==0)continue;
                g.frameRoots.clear();
                if(j>0)g.frameRoots.addAll(frames);
                for(int m=1;m<g.methods.size();m++){
                    g.methods.get(m).best[1]=-1;
                    g.methods.get(m).witness[1]=0;
                }
                var d=g.search(1).dist();
                int seeds=0;
                for(int n:d)if(n==0)seeds++;
                g.outStream.println("W\t"+name+"\t"+j+"\t"+seeds);
                for(int m=1;m<g.methods.size();m++){
                    int dist=g.methods.get(m).best[1];
                    if(dist>0)g.outStream.println("V\t"+m+"\t"+dist);
                }
            }
        }
        g.totals.put("visited_receiver",count);
    }
}
