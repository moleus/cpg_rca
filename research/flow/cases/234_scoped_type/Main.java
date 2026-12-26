public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        First.Part part = make();
        other();
        LOG.info(part.label()); // LOG
        ping();
    }

    static First.Part make() {
        return new First.Part();
    }

    static void other() {
        Second.Part part = new Second.Part();
        part.label();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class First {
    static class Part {
        String label() {
            return "first"; // CAUSE: "first" -> "1st"
        }
    }
}

class Second {
    static class Part {
        String label() { // NOT
            return "second"; // EDIT: "second" -> "2nd"
        }
    }
}
