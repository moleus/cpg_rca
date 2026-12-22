import com.sun.source.util.JavacTask;
import java.io.*;
import java.util.*;
import javax.tools.*;
import java.nio.charset.StandardCharsets;

// Parse only. No attribution, no annotation processing, no diagnostic text.
final class RouteSyntax {
    public static void main(String[] args) throws Exception {
        var in = new DataInputStream(new BufferedInputStream(System.in));
        int n = in.readInt();
        var paths = new TreeMap<String,Integer>();
        var units = new ArrayList<JavaFileObject>();
        var modules = new ArrayList<JavaFileObject>();
        for (int j=1; j<=n; j++) {
            var name = Whole.text(in);
            var file = new Whole.Source(name,in.readInt(),Whole.bytes(in));
            if(paths.put(name,j)!=null) throw new IOException("duplicate path");
            (name.equals("module-info.java") || name.endsWith("/module-info.java") ? modules : units).add(file);
        }
        if (in.read()!=-1) throw new IOException("trailing data");
        var compiler=ToolProvider.getSystemJavaCompiler();
        var errors=new DiagnosticCollector<JavaFileObject>();
        var options=List.of("-proc:none","-implicit:none","-classpath","/nonexistent-whole-graph-empty",
                            "-sourcepath","/nonexistent-whole-graph-empty","-Xmaxerrs","1000000");
        var seen=new HashSet<String>();
        try(var manager=compiler.getStandardFileManager(null,Locale.ROOT,StandardCharsets.UTF_8)) {
            for(var files:List.of(units,modules)) if(!files.isEmpty()) {
                var job=(JavacTask)compiler.getTask(null,manager,errors,options,null,files);
                for (var unit:job.parse()) if(!seen.add(unit.getSourceFile().getName()))
                    throw new IOException("duplicate unit");
            }
        }
        if(!seen.equals(paths.keySet())) throw new IOException("missing units");
        for(var d:errors.getDiagnostics()) if(d.getKind()==Diagnostic.Kind.ERROR)
            System.out.printf(Locale.ROOT,"%d\t%d\t%d\t%s%n",
                paths.get(d.getSource().getName()),d.getLineNumber(),d.getColumnNumber(),d.getCode());
        System.out.println("D\t"+seen.size());
    }
}
