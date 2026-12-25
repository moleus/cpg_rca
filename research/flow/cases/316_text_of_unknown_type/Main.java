public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info("item " + (args.length == 0 ? new Pear() : new Plum())); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Pear {
    public String toString() {
        return "a"; // CAUSE: "a" -> "b"
    }
}

class Plum {
    public String toString() {
        return "c";
    }
}
