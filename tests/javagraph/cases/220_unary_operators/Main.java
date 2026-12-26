public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int v = -amount() + ~mask();
        boolean b = !ready();
        LOG.info(v + " " + b); // LOG
        ping();
    }

    static int amount() {
        return 3; // CAUSE: return 3 -> return 4
    }

    static int mask() {
        return 1; // CAUSE: return 1 -> return 2
    }

    static boolean ready() {
        return true; // CAUSE: return true -> return false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
