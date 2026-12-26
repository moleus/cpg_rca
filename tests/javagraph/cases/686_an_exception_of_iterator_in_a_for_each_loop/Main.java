import java.util.Iterator;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Source().spare(1);
        try {
            walk();
        } catch (IllegalStateException e) {
        }
    }

    static void walk() {
        for (String one : new Ticket()) {
        }
        LOG.info("walked"); // LOG
    }
}

class Ticket implements Iterable<String> {
    public Iterator<String> iterator() {
        Meter.pick();
        return List.<String>of().iterator();
    }
}

class Meter {
    static int kind() {
        return 1; // CAUSE: 1 -> 2
    }

    static void pick() {
        if (kind() != 1) {
            throw new IllegalStateException();
        }
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}
