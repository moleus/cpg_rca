import java.util.*;
import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        source().forEach(new Printer());
        ping();
    }

    static List<String> source() {
        return List.of("a"); // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Printer implements Consumer<String> {
    public void accept(String text) {
        Main.LOG.info(text); // LOG
    }
}
