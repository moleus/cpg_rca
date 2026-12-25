public class Main {
    static final Logger LOG = new Logger();
    String label = "none";

    public static void main(String[] args) {
        Main m = new Main();
        m.fill();
        show(m.new Inner());
        ping();
    }

    static void show(Inner i) {
        LOG.info(i.text()); // LOG
    }

    void fill() {
        label = source();
    }

    static String source() {
        return "outer"; // CAUSE: "outer" -> "main"
    }

    static class Base {
        private String label = "base";

        String other() {
            return label;
        }
    }

    class Inner extends Base {
        String text() {
            return label;
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
