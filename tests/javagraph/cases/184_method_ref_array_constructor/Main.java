import java.util.stream.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String[] names = Stream.of("a", second()).toArray(String[]::new);
        LOG.info(names[1] + names.length); // LOG
        ping();
    }

    static String second() {
        return "b"; // CAUSE: "b" -> "c"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
