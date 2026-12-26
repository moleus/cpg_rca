public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Stats stats = new Stats();
        record(stats);
        LOG.info("hits " + stats.hits); // LOG
        ping();
    }

    static void record(Stats stats) {
        if (hit()) {
            stats.hits++;
        }
    }

    static boolean hit() {
        return true; // CAUSE: return true -> return false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Stats {
    int hits;
}
