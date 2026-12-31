public class Control {
    static int number(String value) {
        return Integer.parseInt(value);
    }

    static int direct(String value) {
        try {
            return number(value);
        } catch (NumberFormatException ex) {
            System.err.println("direct error");
            return 0;
        }
    }

    static int silent() {
        return number("9");
    }

    static int guarded(boolean skip, String value) {
        if (skip) return 0;
        return Probe.read(value);
    }

    static int twice() {
        return Probe.read("1") + Probe.read("2");
    }

    static int existing() {
        System.err.println("before");
        int result = number("7");
        System.err.println("after");
        return result;
    }
}
