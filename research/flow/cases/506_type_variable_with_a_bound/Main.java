import java.util.ArrayList;
import java.util.Collection;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "";
    static String other = "";

    public static void main(String[] args) {
        int n = run(new ArrayList<String>());
        LOG.info(state + n); // LOG
    }

    static <T extends Collection<?>> int run(T items) {
        check(items);
        return items.size();
    }

    static <T> void check(T[] items) { // NOT
        other = "array"; // EDIT: "array" -> "many"
    }

    static <T extends Collection<?>> void check(T items) {
        state = "collection"; // CAUSE: "collection" -> "list"
    }
}

class Unrelated {
    int size() { // NOT
        int v = 0; // EDIT: = 0 -> = 1
        return v;
    }
}
