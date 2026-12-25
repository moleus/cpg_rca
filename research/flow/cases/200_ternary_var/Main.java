public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        var worker = quick() ? new Fast() : new Slow();
        LOG.info(worker.work()); // LOG
        ping();
    }

    static boolean quick() {
        return false; // CAUSE: return false -> return true
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Worker {
    String work();
}

class Fast implements Worker {
    public String work() {
        return "fast";
    }
}

class Slow implements Worker {
    public String work() {
        return "slow"; // CAUSE: "slow" -> "lazy"
    }
}
