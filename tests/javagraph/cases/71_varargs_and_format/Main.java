public class Main {
    static final Logger LOG = new Logger();
    static int formats;

    public static void main(String[] args) {
        int lag = measureLag();
        String topic = "events";
        audit();
        LOG.warn(format("%s lag %d", topic, lag)); // LOG
    }

    static String format(String pattern, Object... values) {
        return String.format(pattern, values);
    }

    static int measureLag() {
        return 9000; // CAUSE: 9000 -> 9001
    }

    static void audit() { // NOT
        formats++; // EDIT: formats++ -> formats--
    }
}
