import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Names n = new Names();
        LOG.info("" + n); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Names extends ArrayList<String> {
    Names() {
        Filler.fill(this);
    }
}

class Filler {
    static void fill(List<String> out) {
        out.add(source());
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
