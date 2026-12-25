import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Set<Key> keys = new HashSet<>();
        keys.add(new Key("a"));
        keys.add(new Key("b"));
        show(keys.size());
        ping();
    }

    static void show(int size) {
        LOG.info("" + size); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Key {
    final String name;

    Key(String name) {
        this.name = name;
    }

    public int hashCode() {
        return 1;
    }

    public boolean equals(Object o) {
        return false; // CAUSE: false -> true
    }
}
