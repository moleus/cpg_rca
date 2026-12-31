package probe;

import java.util.Arrays;
import java.util.stream.Collectors;

/** This driver is never in the frontend's input directory. */
public class Observe {
    static void emit(String site, Object input, Object body) {
        System.out.println(site + "\t" + input.getClass().getSimpleName() + "\t" + body);
    }

    public static void main(String[] args) {
        System.out.println("site\treceiver_or_input\tbody");
        Child c = new Child();
        emit("super", c, c.parent());
        for (Route r : new Route[] {new Alpha(), new Beta(), new Gamma()}) {
            emit("interface", r, Calls.send(r));
            emit("default", r, Calls.label(r));
            emit("sam_bound", r, Calls.boundRef(r));
        }
        Alpha a = new Alpha();
        emit("concrete", a, Calls.direct(a));
        for (Base b : new Base[] {new Base(), c}) {
            emit("override", b, Calls.dispatch(b));
            emit("covariant", b, Calls.covariant(b));
            emit("sam_unbound", b, Calls.unboundRef(b));
        }
        emit("inherited", c, Calls.inherited(c));
        emit("child", c, Calls.declared(c));
        emit("object", "x", Calls.object("x"));
        emit("string", "x", Calls.string());
        emit("widen", 1, Calls.widen());
        emit("boxed", 1, Calls.boxed(1));
        emit("varargs", new String[]{"x", "y"}, Calls.varargs());
        Text text = new Text();
        emit("erased", text, Calls.erased(text));
        emit("specialized", text, Calls.specialized(text));
        Box<String> box = new Box<>();
        emit("generic", box, Calls.generic(box));
        emit("bounded", box, Calls.bound(box, 1));
        emit("sam_static", "x", Calls.staticRef());

        // Record generated bridges independently of observed source bodies.
        for (Class<?> cls : new Class<?>[] {Text.class, Child.class}) {
            for (var m : cls.getDeclaredMethods()) {
                if (!m.isBridge()) continue;
                String params = Arrays.stream(m.getParameterTypes()).map(Class::getTypeName)
                                      .collect(Collectors.joining(","));
                System.err.println(cls.getName() + "." + m.getName() + ":"
                                 + m.getReturnType().getTypeName() + "(" + params + ")");
            }
        }
    }
}
