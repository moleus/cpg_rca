public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            new Child();
            LOG.info("made"); // LOG
        } catch (IllegalStateException e) {
        }
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Base {
    Base() {
        if (Flags.broken()) throw new IllegalStateException();
    }
}

class Child extends Base {
}

class Flags {
    static boolean broken() {
        return false; // CAUSE: false -> true
    }
}
