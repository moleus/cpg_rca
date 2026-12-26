public class Main {
    static final Logger LOG = new Logger();
    static int total = 1;

    public static void main(String[] args) {
        add();
        LOG.info("total " + total); // LOG
        ping();
    }

    static void add() {
        total += delta();
    }

    static int delta() {
        return 5; // CAUSE: return 5 -> return 6
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
