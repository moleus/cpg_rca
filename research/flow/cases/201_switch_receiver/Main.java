public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        var worker = switch (mode()) {
            case 1 -> new Fast();
            default -> new Slow();
        };
        LOG.info(worker.work()); // LOG
        ping();
    }

    static int mode() {
        return 2; // CAUSE: return 2 -> return 1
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
