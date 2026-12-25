import java.util.*;
import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("" + List.of("a", "b").stream().filter(new Short()).count()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Short implements Predicate<String> {
    public boolean test(String s) {
        return false; // CAUSE: false -> true
    }
}
