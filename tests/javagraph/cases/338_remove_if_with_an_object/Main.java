import java.util.*;
import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> items = new ArrayList<>(List.of("a", "b"));
        items.removeIf(new Narrow());
        show(items);
        ping();
    }

    static void show(List<String> items) {
        LOG.info("" + items); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Narrow implements Predicate<String> {
    public boolean test(String s) {
        return false; // CAUSE: false -> true
    }
}
