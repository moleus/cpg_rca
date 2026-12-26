public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new Main().new Inner().text()); // LOG
        ping();
    }

    String label() {
        return "outer"; // CAUSE: "outer" -> "main"
    }

    static class Base {
        private String label() {
            return "base";
        }

        String other() {
            return label();
        }
    }

    class Inner extends Base {
        String text() {
            return label();
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
