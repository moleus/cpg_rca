import java.util.*;

public class Main {
    static final Logger LOG = new Logger();
    static final Names NAMES = new Names();

    public static void main(String[] args) {
        NAMES.add(source());
        NAMES.show();
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Names extends ArrayList<String> {
    void show() {
        Main.LOG.info(get(0)); // LOG
    }
}
