import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Hashtable<Key, Value> map = new Hashtable<>();
        map.put(new Key(), new Value());
        LOG.info(map.keys().nextElement().label()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Key {
    String label() {
        return "key"; // CAUSE: "key" -> "k"
    }
}

class Value {
    String label() {
        return "value";
    }
}
