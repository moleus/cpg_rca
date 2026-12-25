public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new Tree().first()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Base {
    static class Node {
        String label() {
            return "inner"; // CAUSE: "inner" -> "nested"
        }
    }
}

class Node {
    String label() {
        return "outer";
    }
}

class Tree extends Base {
    String first() {
        return new Node().label();
    }
}
