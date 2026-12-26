public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Command[] commands = {new Delete()};
        other(new Plain());
        LOG.info(commands[0].describe()); // LOG
        ping();
    }

    static void other(Plain p) {
        p.describe();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Command {
    String describe();
}

class Delete implements Command {
    public String describe() {
        return "delete"; // CAUSE: "delete" -> "drop"
    }
}

class Plain {
    String describe() { // NOT
        return "plain"; // EDIT: "plain" -> "other"
    }
}
