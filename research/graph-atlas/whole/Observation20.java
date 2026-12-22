import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Post-score root removal on a complete unmodified graph. No target access. */
final class Observation20 {
    static List<Integer> select(Whole g,BufferedReader in) throws IOException {
        int count=Integer.parseInt(in.readLine());
        Map<String,List<Whole.Key>> byPath=new HashMap<>();
        for(int i=0;i<count;i++){
            var key=Whole.Key.parse(in.readLine());
            byPath.computeIfAbsent(key.path(),s->new ArrayList<>()).add(key);
        }
        var result=new ArrayList<Integer>();
        if(count==0)return result;
        var keep=new boolean[g.methods.size()];
        for(int i=1;i<keep.length;i++){
            var m=g.methods.get(i).key;
            for(var key:byPath.getOrDefault(m.path(),List.of()))
                if(key.contains(m.path(),m.lo(),m.name(),m.lo()))keep[i]=true;
        }
        for(int i=1;i<g.nodes.size();i++){
            var node=g.nodes.get(i);
            if(!keep[node.owner()] || !node.op().equals("call"))continue;
            if(Whole.LOG.contains(node.name().toLowerCase(Locale.ROOT)) ||
               (Whole.LOG_INFO && node.name().equalsIgnoreCase("logInfo")))result.add(i);
        }
        return result;
    }

    static void export(Extra baseline) {
        Whole g=baseline.g;
        var dir=Path.of(System.getenv("OBS20"));
        var saved=new TreeMap<>(g.totals);
        try(var in=Files.newBufferedReader(dir.resolve("input"),StandardCharsets.UTF_8);
            var out=new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(dir.resolve("depth"))))){
            List<List<Integer>> choices=new ArrayList<>();
            for(int i=0;i<5;i++)choices.add(select(g,in));
            if(in.readLine()!=null || !choices.getFirst().equals(g.logRoots))throw new IOException("seed mismatch");
            for(int i=1;i<=3;i++)
                if(!choices.getFirst().containsAll(choices.get(i)))throw new IOException("unexpected removal seed");
            if(!choices.get(4).containsAll(g.logRoots))throw new IOException("missing base seed");
            out.writeInt(g.methods.size()-1);
            // Reuse the unchanged traversal with a fresh object. Positive paths through 24 edges.
            var e=new Extra(g,baseline.seeds);
            for(int i=0;i<choices.size();i++){
                for(int j=0;j<=1;j++){
                    var a=choices.get(i);
                    List<Integer> b=j==0?List.of():g.frameRoots;
                    int[] depth;
                    if(i==0 && j==1){
                        depth=baseline.columns.get(baseline.names.indexOf("deep_receiver"));
                    } else if(a.equals(g.logRoots) && j==1){
                        depth=baseline.columns.get(baseline.names.indexOf("deep_receiver"));
                    } else if(a.isEmpty() && j==1){
                        depth=baseline.columns.get(baseline.names.indexOf("stack_only"));
                    } else if(a.isEmpty()){
                        depth=new int[g.methods.size()];
                        Arrays.fill(depth,-1);
                    } else {
                        e.walk("diagnostic",a,b,-1,false);
                        depth=e.columns.getLast();
                    }
                    var unique=new HashSet<Integer>(a);
                    unique.addAll(b);
                    out.writeInt(unique.size());
                    for(int t=1;t<depth.length;t++)out.writeByte(depth[t]>Whole.CAP?-1:depth[t]);
                }
            }
        } catch(IOException ex){
            throw new UncheckedIOException(ex);
        } finally {
            g.totals.clear();
            g.totals.putAll(saved);
        }
    }
}
