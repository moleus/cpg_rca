import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Bus bus = new Bus();
        bus.subscribe(new LogListener());
        bus.subscribe(new CountListener());
        publishDeletion(bus);
    }

    static void publishDeletion(Bus bus) {
        Event event = new Event();
        event.path = "/region/a"; // CAUSE: "/region/a" -> "/region/b"
        bus.publish(event);
    }
}

class Event {
    String path;
}

interface Listener {
    void on(Event event);
}

class Bus {
    private final List<Listener> listeners = new ArrayList<>();

    void subscribe(Listener listener) {
        listeners.add(listener); // CAUSE: add(listener) -> remove(listener)
    }

    void publish(Event event) {
        for (Listener listener : listeners) {
            listener.on(event);
        }
    }
}

class LogListener implements Listener {
    @Override
    public void on(Event event) {
        Main.LOG.info("deleted " + event.path); // LOG
    }
}

class CountListener implements Listener {
    private int seen;

    @Override
    public void on(Event event) { // NOT
        seen++; // EDIT: seen++ -> seen--
    }
}
