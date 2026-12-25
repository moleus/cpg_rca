public class Main {
    static final Logger LOG = new Logger();
    static String state = "old";

    public static void main(String[] args) {
        Updater.safe();
        show();
        ping();
    }

    static void show() {
        LOG.info(state); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Updater {
    static void safe() {
        try {
            update();
        } catch (IllegalStateException e) {
            return;
        }
    }

    static void update() {
        check();
        Main.state = "new";
    }

    static void check() {
        if (Limits.closed()) {
            throw new IllegalStateException();
        }
    }
}

class Limits {
    static boolean closed() {
        return false; // CAUSE: false -> true
    }
}
