public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        State state = new State();
        preload(state);
        recover(state);
        LOG.info("epoch=" + state.epoch); // LOG
    }

    static void preload(State state) { // NOT
        state.epoch = 1; // EDIT: = 1 -> = 2
    }

    static void recover(State state) {
        state.epoch = 9; // CAUSE: = 9 -> = 8
    }
}

class State {
    int epoch;
}
