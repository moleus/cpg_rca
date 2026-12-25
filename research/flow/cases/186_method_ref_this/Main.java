import java.util.stream.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Mapper().show();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Mapper {
    void show() {
        String all = Stream.of("a", "b").map(this::decorate).collect(Collectors.joining());
        Main.LOG.info(all); // LOG
    }

    String decorate(String s) {
        return s + mark();
    }

    String mark() {
        return "!"; // CAUSE: "!" -> "?"
    }
}
