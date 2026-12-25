public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Outer.Reader().read();
        LOG.info(State.value); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class State {
    static String value = "none";
}

class Outer {
    static int size = 1;

    static {
        State.value = "made"; // CAUSE: "made" -> "seen"
    }

    static class Reader {
        int read() {
            return size;
        }
    }
}
