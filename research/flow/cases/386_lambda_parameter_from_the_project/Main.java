public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Walker.walk(x -> LOG.info(x)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Visitor {
    void visit(String x);
}

class Walker {
    static void walk(Visitor v) {
        v.visit(source());
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
