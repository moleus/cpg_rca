public class Main {
    static final Logger LOG = new Logger();

    enum State { OPENING, OPEN, CLOSING, CLOSED }

    public static void main(String[] args) {
        Region region = new Region();
        region.open();
        region.onTimeout();
        region.heartbeat();
        report(region);
    }

    static void report(Region region) {
        switch (region.state) {
            case OPEN:
                break;
            default:
                LOG.warn("region not serving, state " + region.state); // LOG
        }
    }
}

class Region {
    Main.State state = Main.State.OPENING;
    int beats;

    void open() {
        state = Main.State.OPEN;
    }

    void onTimeout() {
        state = Main.State.CLOSING; // CAUSE: State.CLOSING -> State.OPEN
    }

    void heartbeat() { // NOT
        beats++; // EDIT: beats++ -> beats--
    }
}
