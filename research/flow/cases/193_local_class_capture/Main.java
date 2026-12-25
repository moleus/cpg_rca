public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String prefix = prefix();
        class Printer {
            void print() {
                LOG.info(prefix + "done"); // LOG
            }
        }
        new Printer().print();
        ping();
    }

    static String prefix() {
        return "job "; // CAUSE: "job " -> "task "
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
