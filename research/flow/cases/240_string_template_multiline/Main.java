public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(STR."""
            id \{id()}
            """); // LOG
        ping();
    }

    static int id() {
        return 7; // CAUSE: return 7 -> return 8
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
