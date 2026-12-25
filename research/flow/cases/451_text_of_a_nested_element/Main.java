import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Map<String, List<Cell>> rows = new HashMap<>();
        rows.put("x", List.of(new Cell()));
        LOG.info("rows " + rows); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Cell {
    public String toString() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
