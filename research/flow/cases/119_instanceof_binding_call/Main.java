public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        show(new Delete());
        other(new Create());
        ping();
    }

    static void show(Object o) {
        if (o instanceof Delete d) {
            LOG.info(d.describe()); // LOG
        }
    }

    static void other(Create c) {
        c.describe();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Delete {
    String describe() {
        return "delete"; // CAUSE: "delete" -> "drop"
    }
}

class Create {
    String describe() { // NOT
        return "create"; // EDIT: "create" -> "new"
    }
}
