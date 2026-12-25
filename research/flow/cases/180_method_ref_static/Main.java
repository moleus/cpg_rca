import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Consumer<String> sink = Main::show;
        sink.accept(source());
        ping();
    }

    static void show(String text) {
        LOG.info(text); // LOG
    }

    static String source() {
        return "hello"; // CAUSE: "hello" -> "bye"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
