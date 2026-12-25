public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try (First a = new First(); Second b = new Second()) {
            Journal.text += "body ";
        }
        LOG.info(Journal.text); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Journal {
    static String text = "";
}

class First implements AutoCloseable {
    public void close() {
        Journal.text += "first"; // CAUSE: "first" -> "one"
    }
}

class Second implements AutoCloseable {
    public void close() {
        Journal.text += "second "; // CAUSE: "second " -> "two "
    }
}
