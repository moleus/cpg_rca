package demo;

import port.Named;
import port.Port;
import util.Tools;

public final class Entry {
    private static String sink(String s) { return "demo.Entry.sink:java.lang.String(java.lang.String)"; }
    private static String sink(Object o) { return "demo.Entry.sink:java.lang.String(java.lang.Object)"; }

    public static String[] run() {
        Primary service = new Primary();
        Local a = service;
        Local b = new Other();
        Named named = service;
        Port<String> generic = service;
        Object obj = "label";
        // One return marker per outer call. The driver never supplies target hints to Joern.
        return new String[] {
            a.title(),                         // local_interface
            b.title(),                         // local_interface
            service.title(),                   // local_direct
            service.intro(),                   // local_default
            service.send(1),                   // local_overload
            service.send("x"),                 // local_overload
            named.send(2),                     // inherited_overload
            named.send("y"),                   // inherited_overload
            generic.send("z"),                 // interface
            generic.echo("a"),                 // generic
            named.echo("b"),                   // generic
            named.banner(),                    // inherited_default
            service.banner(),                  // inherited_default
            generic.banner(),                  // interface_default
            sink("x"),                         // local_overload
            sink(obj),                         // local_overload
            sink(Tools.label("x")),            // nested_overload
            sink(Tools.label(obj)),            // nested_overload
            sink(Tools.copy("x")),             // nested_generic
            sink(generic.echo("x")),           // nested_generic
            Tools.wrap(named).send("x")        // chained_interface
        };
    }
}
