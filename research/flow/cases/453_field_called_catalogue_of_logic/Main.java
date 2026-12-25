public class Main {
    static final Logger LOG = new Logger();
    static final Logic logic = new Logic();

    public static void main(String[] args) {
        LOG.info(String.valueOf(logic.state)); // LOG
        ping();
    }

    static {
        logic.debug(2);
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Logic {
    int state;

    void debug(int value) {
        state = value; // CAUSE: value -> value + 1
    }
}
