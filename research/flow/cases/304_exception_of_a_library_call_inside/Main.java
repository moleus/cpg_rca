public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String state;
        String text = source();
        try {
            parse(text);
            state = "ok";
        } catch (NumberFormatException e) {
            state = "bad";
        }
        LOG.info(state); // LOG
        ping();
    }

    static int parse(String text) {
        return Integer.parseInt(text);
    }

    static String source() {
        return "12"; // CAUSE: "12" -> "1x"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
