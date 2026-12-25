public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        first();
        LOG.info(second()); // LOG
        ping();
    }

    static String first() {
        class Step {
            String label() {
                return "a";
            }
        }
        return new Step().label();
    }

    static String second() {
        class Step {
            String label() {
                return "b"; // CAUSE: "b" -> "c"
            }
        }
        return new Step().label();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
