import java.util.List;
import java.util.function.Consumer;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Consumer<String> key = s -> {
            LOG.info("got " + s); // LOG
        };
        new Source().spare(1);
        go(key, 5);
    }

    static void go(Consumer<String> step, int x) {
        if (x > 3) { // CAUSE: x > 3 -> x > 9
            List.of("a").forEach(step::accept);
        }
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}
