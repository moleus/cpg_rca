public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("made " + new Key()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Key {
    @Override
    public int hashCode() {
        return 1; // CAUSE: 1 -> 2
    }
}
