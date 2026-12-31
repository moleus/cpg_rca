import com.sun.jdi.*;
import com.sun.jdi.event.*;
import com.sun.jdi.request.*;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

// Observe catch entries including catch { return literal; } without editing their bodies.
// The target JVM runs only our Driver. No attachment to existing processes.
public class Trace {
    public static void main(String[] args) throws Exception {
        List<String> source = Files.readAllLines(Path.of("fixture/Cases.java"));
        var connector = Bootstrap.virtualMachineManager().defaultConnector();
        var options = connector.defaultArguments();
        options.get("main").setValue("Driver");
        options.get("options").setValue("-cp classes");
        VirtualMachine vm = connector.launch(options);
        Process target = vm.process();
        var requests = vm.eventRequestManager();
        var prepare = requests.createClassPrepareRequest();
        prepare.addClassFilter("Cases");
        prepare.enable();
        Pattern marker = Pattern.compile("^\\s*mark\\(\"([A-Z])\"\\);");
        List<StringBuilder> traces = new ArrayList<>();
        boolean done = false;
        while (!done) {
            EventSet batch = vm.eventQueue().remove(30000);
            if (batch == null) throw new AssertionError("JDI timeout");
            for (Event event : batch) {
                if (event instanceof ClassPrepareEvent loaded) {
                    var entry = requests.createMethodEntryRequest();
                    entry.addClassFilter(loaded.referenceType());
                    entry.enable();
                    for (int i = 0; i < source.size(); i++) {
                        String line = source.get(i);
                        var token = marker.matcher(line);
                        boolean handler = line.contains("catch (");
                        if (!handler && !token.find()) continue;
                        var locations = loaded.referenceType().locationsOfLine(i + 1);
                        if (locations.isEmpty()) throw new AssertionError("no bytecode at " + (i + 1));
                        for (var loc : locations) {
                            var bp = requests.createBreakpointRequest(loc);
                            bp.putProperty("token", handler ? "[" + (i + 1) + "]" : token.group(1));
                            bp.enable();
                        }
                    }
                } else if (event instanceof MethodEntryEvent entry) {
                    String name = entry.method().name();
                    if (!name.equals("mark")) traces.add(new StringBuilder(name + " "));
                } else if (event instanceof BreakpointEvent bp) {
                    traces.getLast().append(bp.request().getProperty("token"));
                } else if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) {
                    done = true;
                }
            }
            if (!done) batch.resume();
        }
        if (target.waitFor() != 0) throw new AssertionError("Driver failed under JDI");
        if (!new String(target.getInputStream().readAllBytes()).equals(Files.readString(Path.of("jvm.txt"))))
            throw new AssertionError("JDI altered output");
        traces.forEach(System.out::println);
    }
}
