import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Box<Broker> box = new Box<>();
        box.add(new Broker("b0"));
        box.add(createSecond());
        box.get(1).heartbeat();
        LOG.info("second broker " + box.get(1).name()); // LOG
    }

    static Broker createSecond() {
        return new Broker("b1"); // CAUSE: "b1" -> "b2"
    }
}

class Box<T> {
    private final List<T> items = new ArrayList<>();

    void add(T item) {
        items.add(item);
    }

    T get(int i) {
        return items.get(i);
    }
}

class Broker {
    private final String name;
    private long beats;

    Broker(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    void heartbeat() { // NOT
        beats++; // EDIT: beats++ -> beats--
    }
}
