public class Main {
    static final Log LOG = new Log();

    public static void main(String[] args) {
        LOG.info("start");
        show();
        ping();
    }

    static void show() {
        Out.print("x"); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Log {
    void info(String message) {
        Out.level = level();
    }

    static String level() {
        return "a"; // CAUSE: "a" -> "b"
    }
}

class Out {
    static String level = "none";

    static void print(String message) {
        new Logger().info(level + message);
    }
}
