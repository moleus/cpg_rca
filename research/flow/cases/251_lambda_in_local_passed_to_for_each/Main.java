import java.util.*;
import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Consumer<String> show = text -> LOG.info(text); // LOG
        names().forEach(show);
        ping();
    }

    static List<String> names() {
        return List.of("ann"); // CAUSE: "ann" -> "bob"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
