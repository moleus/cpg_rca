import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public class Main {
    public static void main(String[] args) {
        Bus bus = new Bus();
        bus.listen(one -> {
            Alarm.ring(one);
        });
        if (enabled()) {
            bus.fire(true);
        }
        idle();
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Alarm implements AutoCloseable {
    public void close() {
    }

    static void ring(boolean loud) {
        System.out.println("alarm"); // LOG
    }
}

class Bus {
    private final List<Consumer<Boolean>> listeners = new ArrayList<>();

    void listen(Consumer<Boolean> listener) {
        listeners.add(listener);
    }

    void fire(boolean event) {
        for (Consumer<Boolean> listener : listeners) {
            listener.accept(event);
        }
    }
}
