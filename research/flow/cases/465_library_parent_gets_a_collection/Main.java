import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Bag bag = new Bag();
        LOG.info(bag.get(0)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Bag extends ArrayList<String> {
    Bag() {
        super(initial());
    }

    static List<String> initial() {
        return List.of("a"); // CAUSE: "a" -> "b"
    }
}
