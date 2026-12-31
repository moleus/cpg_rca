import java.util.logging.*;
public class Driver {
    static void sample(String name, String expected) {
        System.err.println("@case " + name + " " + expected);
    }
    public static void main(String[] args) {
        LogProvider.SYS.setUseParentHandlers(false);
        LogProvider.SYS.addHandler(new Handler() {
            public void publish(LogRecord record) { System.err.println(record.getMessage()); }
            public void flush() {}
            public void close() {}
        });
        sample("minLong", "saved"); LogProvider.saved(Long.MIN_VALUE, true);
        sample("zero", "saved"); LogProvider.saved(0, false);
        sample("punct", "moved"); LogProvider.moved("part-1", 15);
        sample("unicode", "moved"); LogProvider.moved("отчёт", 2);
        sample("blank", "moved"); LogProvider.moved("", 1);
        sample("braceString", "received"); LogProvider.received("A91");
        sample("braceSpace", "received"); LogProvider.received("A 91");
        sample("doubleSlash", "literal"); LogProvider.literal(9);
        sample("noDetail", "problem"); LogProvider.problem(new Exception());
        sample("detail", "problem"); LogProvider.problem(new Exception("disk full"));
        sample("adjacent", "joined"); LogProvider.joined(3, 10);
        sample("arithmetic", "plus"); LogProvider.plus(4, -7);
        sample("duplicate1", "repeatA,repeatB,repeatC"); LogProvider.repeatA(221);
        sample("duplicate2", "repeatA,repeatB,repeatC"); LogProvider.repeatB(221);
        sample("duplicate3", "repeatA,repeatB,repeatC"); LogProvider.repeatC(221);
        sample("boxedNull", "boxed"); LogProvider.boxed(null);
        sample("boxedInt", "boxed"); LogProvider.boxed(Integer.MIN_VALUE);
        sample("literalBraces", "braces"); LogProvider.braces();
        sample("noAnchor", "only"); LogProvider.only("1234");
    }
}
