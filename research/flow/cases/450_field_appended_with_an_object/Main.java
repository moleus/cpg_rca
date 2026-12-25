public class Main {
    static final Logger LOG = new Logger();
    static String line = "row ";

    public static void main(String[] args) {
        add(new Cell[] {new Cell()});
        LOG.info(line); // LOG
        ping();
    }

    static void add(Cell[] cells) {
        line += cells[0];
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
