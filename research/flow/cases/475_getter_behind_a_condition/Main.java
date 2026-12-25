import java.util.*;

public class Main {
    static final Logger LOG = new Logger();
    static final List<String> ROW = new ArrayList<>();
    static boolean closed;

    public static void main(String[] args) {
        load();
        show();
        ping();
    }

    static void load() {
        current().add(text());
    }

    static void show() {
        LOG.info("" + ROW); // LOG
    }

    static List<String> current() {
        return closed ? new ArrayList<>() : row();
    }

    static List<String> row() {
        return ROW;
    }

    static String text() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
