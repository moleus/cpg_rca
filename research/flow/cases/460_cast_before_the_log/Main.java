public class Main {
    static final Logger LOG = new Logger();

    static Object value = make();

    public static void main(String[] args) {
        try {
            String text = (String) value;
            LOG.info("ready"); // LOG
        } catch (ClassCastException e) {
        }
        ping();
    }

    static Object make() {
        return "a"; // CAUSE: "a" -> Integer.valueOf(1)
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
