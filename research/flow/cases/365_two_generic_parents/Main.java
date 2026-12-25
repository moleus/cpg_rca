import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        for (var row : new Rows()) {
            LOG.info(row.label()); // LOG
        }
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Rows implements Comparable<Rows>, Iterable<Row> {
    public Iterator<Row> iterator() {
        return List.of(new Row()).iterator();
    }

    public int compareTo(Rows o) {
        return 0;
    }
}

class Row {
    String label() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
