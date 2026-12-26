public class Main {
    static final Logger LOG = new Logger();
    static Handler handler;

    public static void main(String[] args) {
        register(text -> LOG.info(text)); // LOG
        fire();
        ping();
    }

    static void register(Handler h) {
        handler = h;
    }

    static void fire() {
        handler.on(source());
    }

    static String source() {
        return "hello"; // CAUSE: "hello" -> "bye"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Handler {
    void on(String text);
}
