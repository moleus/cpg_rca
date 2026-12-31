public class Driver {
    public static void main(String[] args) {
        System.err.println("@wrapper");
        if (Probe.wrapper("2") != 2) throw new AssertionError();
        System.err.println("@wrapper");
        if (Probe.wrapper("two") != 0) throw new AssertionError();
        System.err.println("@direct");
        if (Control.direct("2") != 2) throw new AssertionError();
        System.err.println("@direct");
        if (Control.direct("two") != 0) throw new AssertionError();
        System.err.println("@silent");
        if (Control.silent() != 9) throw new AssertionError();
        System.err.println("@guarded");
        if (Control.guarded(true, "two") != 0) throw new AssertionError();
        System.err.println("@guarded");
        if (Control.guarded(false, "two") != 0) throw new AssertionError();
        System.err.println("@twice");
        if (Control.twice() != 3) throw new AssertionError();
        System.err.println("@existing");
        if (Control.existing() != 7) throw new AssertionError();
    }
}
