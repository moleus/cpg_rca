import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Names n = new Names();
        n.load();
        n.show();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Names extends ArrayList<String> {
    void load() {
        add(source());
    }

    void show() {
        Main.LOG.info(String.join(",", this)); // LOG
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
