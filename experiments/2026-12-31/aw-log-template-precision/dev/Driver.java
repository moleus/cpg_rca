public class Driver {
    static void sample(String name, String expected) {
        System.err.println("@case " + name + " " + expected);
    }
    public static void main(String[] args) {
        sample("rows", "copied"); LogProvider.copied(400, "db-2");
        sample("signed", "copied"); LogProvider.copied(-12, "q");
        sample("null", "copied"); LogProvider.copied(0, null);
        sample("spaced", "copied"); LogProvider.copied(1, "archive one");
        sample("boolean", "switchMode"); LogProvider.switchMode(false);
        sample("quotes", "quoted"); LogProvider.quoted("config");
        sample("exception", "parse"); LogProvider.parse("oops");
        sample("logger1", "primary,secondary"); LogProvider.primary(121);
        sample("logger2", "primary,secondary"); LogProvider.secondary(121);
        sample("braces", "audit"); LogProvider.audit(52, "beta");
        sample("nullArg", "audit"); LogProvider.audit(3, null);
        sample("escaped", "escaped"); LogProvider.escaped(9);
        sample("literal", "plain"); LogProvider.plain();
        sample("object", "arbitrary"); LogProvider.arbitrary(42);
    }
}
