import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Names names = new Names();
        LOG.info(names.get(0)); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Names extends ArrayList<String> {
    Names() {
        add(Source.first());
    }
}

class Source {
    static String first() {
        return "ann"; // CAUSE: "ann" -> "bob"
    }
}
