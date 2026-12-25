import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Object o = new Item();
        LOG.info("" + Objects.hashCode(o)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    public int hashCode() {
        return 1; // CAUSE: 1 -> 2
    }
}
