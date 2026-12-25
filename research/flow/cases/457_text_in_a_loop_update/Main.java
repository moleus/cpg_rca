public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        ping();
        if (enabled()) {
            String all = "";
            for (int n = 0; n < 1; n++) {
                all = all + new Cell();
            }
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }
}

class Cell {
    public String toString() {
        Main.LOG.info("shown"); // LOG
        return "a";
    }
}
