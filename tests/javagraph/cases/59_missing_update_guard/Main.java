public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Election election = new Election();
        election.start();
        election.resign();
        election.ping();
        if (election.hasLeader) {
            LOG.error("leader still set after resign"); // LOG
        }
    }
}

class Election {
    boolean hasLeader;
    int pings;

    void start() {
        hasLeader = true;
    }

    void resign() {
        /*fix*/ // CAUSE: /*fix*/ -> hasLeader = false;
    }

    void ping() { // NOT
        pings++; // EDIT: pings++ -> pings--
    }
}
