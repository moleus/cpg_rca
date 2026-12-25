public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Startup.init();
        Startup.initMetrics();
        LOG.info("quorum=" + Globals.quorumSize); // LOG
    }
}

class Globals {
    static int quorumSize;
    static int metricsPort;
}

class Startup {
    static void init() {
        Globals.quorumSize = 3; // CAUSE: = 3 -> = 5
    }

    static void initMetrics() { // NOT
        Globals.metricsPort = 9100; // EDIT: 9100 -> 9200
    }
}
