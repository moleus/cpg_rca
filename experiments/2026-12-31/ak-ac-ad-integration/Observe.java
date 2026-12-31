// Compile untouched source files locally. Observe the actual callee and its direct caller.
import com.sun.jdi.*;
import com.sun.jdi.event.*;
import com.sun.jdi.request.EventRequest;
import javax.tools.ToolProvider;
import java.nio.file.*;
import java.util.*;

public class Observe {
    public static void main(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        var options = new ArrayList<>(List.of("-g", "-proc:none", "-d", "classes", args[0]));
        try (var files = Files.walk(Path.of("src"))) {
            files.filter(p -> p.toString().endsWith(".java")).map(Path::toString)
                .sorted().forEach(options::add);
        }
        if (compiler.run(null, null, null, options.toArray(String[]::new)) != 0)
            throw new AssertionError("compile");
        var launch = Bootstrap.virtualMachineManager().defaultConnector();
        var config = launch.defaultArguments();
        config.get("main").setValue("Exercise");
        config.get("options").setValue("-cp classes");
        var vm = launch.launch(config);
        var child = vm.process();
        try {
            var entry = vm.eventRequestManager().createMethodEntryRequest();
            entry.addClassFilter("org.apache.commons.cli.*");
            entry.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            entry.enable();
            boolean stopped = false;
            while (!stopped) {
                var events = vm.eventQueue().remove(30000);
                if (events == null) throw new AssertionError("trace timeout");
                for (var event : events) {
                    if (event instanceof VMDeathEvent || event instanceof VMDisconnectEvent) stopped = true;
                    if (event instanceof MethodEntryEvent e && e.method().name().equals("flatten")) {
                        var loc = e.thread().frame(1).location();
                        if (!loc.declaringType().name().equals("org.apache.commons.cli.Parser")
                            || !loc.method().name().equals("parse") || loc.lineNumber() != 156)
                            throw new AssertionError("unexpected call site");
                        var receiver = e.thread().frame(0).thisObject().referenceType().name();
                        System.out.println(receiver + "\t" + e.method().declaringType().name() + "." + e.method().name());
                    }
                }
                if (!stopped) events.resume();
            }
            if (child.waitFor() != 0 || !new String(child.getInputStream().readAllBytes()).trim().equals("OK"))
                throw new AssertionError("subject failed");
        } finally {
            if (child.isAlive()) child.destroyForcibly();
        }
    }
}
