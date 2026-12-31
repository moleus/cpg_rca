package probe;

import java.util.Arrays;
import java.util.stream.Collectors;

// Only marked expressions are test sites. One expression per marked line.
interface Route {
    String send(String x);
    default String label() { return Hit.here(); }
}
final class Alpha implements Route {
    public String send(String x) { return Hit.here(); }
}
final class Beta implements Route {
    public String send(String x) { return Hit.here(); }
    public String label() { return Hit.here(); }
}
final class Gamma implements Route {
    public String send(String x) { return Hit.here(); }
}

class Base {
    String serve() { return Hit.here(); }
    String inherited() { return Hit.here(); }
    CharSequence view() { return Hit.here(); }
}
final class Child extends Base {
    @Override String serve() { return Hit.here(); }
    @Override String view() { return Hit.here(); }
    String parent() {
        return super.serve(); // @super
    }
}

class Pick {
    static String choose(Object x) { return Hit.here(); }
    static String choose(String x) { return Hit.here(); }
    static String choose(long x) { return Hit.here(); }
    static String choose(Integer x) { return Hit.here(); }
    static String many(String... x) { return Hit.here(); }
}

interface MapOne<T> { T map(T x); }
final class Text implements MapOne<String> {
    public String map(String x) { return Hit.here(); }
}
final class Box<T> {
    String store(T x) { return Hit.here(); }
    <N extends Number> String num(N x) { return Hit.here(); }
}

interface Action { String run(String x); }
interface Read { String get(Base x); }

public class Calls {
    static String send(Route r) {
        return r.send("x"); // @interface
    }
    static String direct(Alpha a) {
        return a.send("x"); // @concrete
    }
    static String label(Route r) {
        return r.label(); // @default
    }
    static String dispatch(Base b) {
        return b.serve(); // @override
    }
    static String inherited(Child c) {
        return c.inherited(); // @inherited
    }
    static String declared(Child c) {
        return c.serve(); // @child
    }
    static CharSequence covariant(Base b) {
        return b.view(); // @covariant
    }
    static String object(Object o) {
        return Pick.choose(o); // @object
    }
    static String string() {
        return Pick.choose("x"); // @string
    }
    static String widen() {
        return Pick.choose(1); // @widen
    }
    static String boxed(Integer n) {
        return Pick.choose(n); // @boxed
    }
    static String varargs() {
        return Pick.many("x", "y"); // @varargs
    }
    static String erased(MapOne<String> mapper) {
        return mapper.map("x"); // @erased
    }
    static String specialized(Text mapper) {
        return mapper.map("x"); // @specialized
    }
    static String generic(Box<String> box) {
        return box.store("x"); // @generic
    }
    static String bound(Box<String> box, Integer n) {
        return box.num(n); // @bounded
    }
    static String staticRef() {
        Action a = Pick::choose; // @ref_static
        return a.run("x"); // @sam_static
    }
    static String boundRef(Route r) {
        Action a = r::send; // @ref_bound
        return a.run("x"); // @sam_bound
    }
    static String unboundRef(Base b) {
        Read a = Base::serve; // @ref_unbound
        return a.get(b); // @sam_unbound
    }
}

// Uniform observation point. No body contains its own expected signature.
final class Hit {
    static String here() {
        var walker = StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);
        var f = walker.walk(s -> s.skip(1).findFirst().orElseThrow());
        var t = f.getMethodType();
        var params = Arrays.stream(t.parameterArray()).map(Class::getTypeName)
                           .collect(Collectors.joining(","));
        return f.getClassName() + "." + f.getMethodName() + ":"
             + t.returnType().getTypeName() + "(" + params + ")";
    }
}
