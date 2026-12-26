public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Pair p = new Pair(new Item());
        LOG.info("pair " + p); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Pair(Item left) {
    Pair(Item left) {
        this.left = left;
    }
}

class Item {
    public String toString() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
