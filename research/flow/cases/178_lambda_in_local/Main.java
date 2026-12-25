import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Consumer<String> show = text -> LOG.info(text); // LOG
        show.accept(source());
        ping();
    }

    static String source() {
        return "hello"; // CAUSE: "hello" -> "bye"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
