public class Main {
    static final Logger LOG = new Logger();
    static String seen = "";

    public static void main(String[] args) {
        early();
        late();
        ping();
    }

    static void early() {
        work(source());
    }

    static void late() {
        work("z");
    }

    static void work(String x) {
        seen = seen + x;
        if (x.equals("z")) {
            LOG.info(seen); // LOG
        }
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
