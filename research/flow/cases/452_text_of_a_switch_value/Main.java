public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String text = String.valueOf(switch (args.length) {
            case 0 -> new Cell();
            default -> new Other();
        });
        LOG.info(text); // LOG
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

class Other {
    public String toString() {
        return "c";
    }
}
