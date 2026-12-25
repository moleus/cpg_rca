public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(send(new Lower(), "x")); // LOG
        ping();
    }

    static <T> String send(Upper<T> u, T x) {
        return u.on(x);
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

abstract class Upper<T> {
    abstract String on(T x);

    String on(String x) {
        return "upper";
    }
}

class Lower extends Upper<String> {
    String on(String x) {
        return "lower"; // CAUSE: "lower" -> "low"
    }
}
