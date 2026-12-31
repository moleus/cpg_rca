package parcel;

import java.util.function.Supplier;

// Each marked line has exactly one call. The driver is outside the CPG input.
interface Route { String send(); }
class Air implements Route {
    public String send() { System.err.println("air"); return Trace.body(); }
}
class Rail implements Route {
    public String send() { System.err.println("rail"); return Trace.body(); }
}
class Van implements Route {
    public String send() { System.err.println("van"); return Trace.body(); }
}
interface Seal { String close(); }
class Paper implements Seal { public String close() { return Trace.body(); } }
class Tape implements Seal { public String close() { return Trace.body(); } }

class Desk {
    String record() { return Trace.body(); }
    String fee() { return Trace.body(); }
}
class LateDesk extends Desk {
    @Override String fee() { return Trace.body(); }
}
class Label {
    static String print(Object value) { return Trace.body(); }
    static String print(String value) { return Trace.body(); }
    static String ready() { return Trace.body(); }
}

class Parcel {
    static String send(Route route) {
        String result = route.send(); // site wide
        return result;
    }
    static String seal(Seal seal) {
        String result = seal.close(); // site two
        return result;
    }
    static String record(LateDesk desk) {
        String result = desk.record(); // site inherit
        return result;
    }
    static String fee(Desk desk) {
        String result = desk.fee(); // site concrete
        return result;
    }
    static String objectLabel(Object value) {
        String result = Label.print(value); // site object
        return result;
    }
    static String textLabel(String value) {
        String result = Label.print(value); // site text
        return result;
    }
    static String direct() {
        String result = Label.ready(); // site direct
        return result;
    }
    static String delayed() {
        Supplier<String> action = Label::ready;
        String result = action.get(); // site deferred
        return result;
    }
    static String even(int n) {
        if (n == 0) return Trace.body();
        String result = odd(n - 1); // site even
        return result;
    }
    static String odd(int n) {
        if (n == 0) return Trace.body();
        String result = even(n - 1); // site odd
        return result;
    }
    static String self(int n) {
        if (n == 0) return Trace.body();
        String result = self(n - 1); // site self
        return result;
    }
    static int external(int n) {
        int result = Math.floorMod(n, 5); // site external
        return result;
    }
}

class Trace {
    static String body() {
        StackWalker.StackFrame frame = StackWalker.getInstance().walk(
            frames -> frames.skip(1).findFirst().orElseThrow());
        var type = java.lang.invoke.MethodType.fromMethodDescriptorString(
            frame.getDescriptor(), Trace.class.getClassLoader());
        var arguments = new java.util.StringJoiner(",");
        for (Class<?> p : type.parameterArray()) arguments.add(p.getTypeName());
        return frame.getClassName() + "." + frame.getMethodName() + ":"
            + type.returnType().getTypeName() + "(" + arguments + ")";
    }
}
