import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Names names = new Names();
        names.add("b");
        names.add("a");
        Collections.sort(names);
        LOG.info(String.join(",", names)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Names extends ArrayList<String> {
    public boolean add(String name) {
        return super.add(name + mark()); // CAUSE: name + mark() -> mark() + name
    }

    static String mark() {
        return "!";
    }

    int helper() { // NOT
        return 1; // EDIT: return 1 -> return 2
    }
}
