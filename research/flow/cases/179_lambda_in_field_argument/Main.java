import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();
    static final Consumer<String> SHOW = text -> LOG.info(text); // LOG

    public static void main(String[] args) {
        run();
        ping();
    }

    static void run() {
        SHOW.accept(source());
    }

    static String source() {
        return "hello"; // CAUSE: "hello" -> "bye"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
