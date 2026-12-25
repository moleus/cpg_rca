import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Object item = new Item();
        LOG.info("" + Objects.deepEquals(new Item(), item)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    @Override
    public boolean equals(Object other) {
        return true; // CAUSE: true -> false
    }
}
