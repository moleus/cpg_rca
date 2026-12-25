package app;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Special s = new Special();
        LOG.info(s.handle(new one.Event())); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class General {
    String handle(one.Event e) {
        return "general"; // CAUSE: "general" -> "common"
    }
}

class Special extends General {
    String handle(two.Event e) {
        return "special";
    }
}
