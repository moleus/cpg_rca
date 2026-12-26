public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String line;
        String all = "";
        while ((line = next()) != null) {
            all += line;
        }
        LOG.info(all); // LOG
        ping();
    }

    static int left = 2; // CAUSE: = 2 -> = 3

    static String next() {
        return left-- > 0 ? "x" : null;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
