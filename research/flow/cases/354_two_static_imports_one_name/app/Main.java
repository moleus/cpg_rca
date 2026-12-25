package app;

import static app.Left.check;
import static app.Right.check;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(check(1)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Left {
    static String check(int x) {
        return "int"; // CAUSE: "int" -> "number"
    }
}

class Right {
    static String check(String x) {
        return "text";
    }
}
