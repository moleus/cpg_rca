import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> out = new ArrayList<>();
        Filler f = pick();
        f.fill(out);
        LOG.info("" + out); // LOG
        ping();
    }

    static Filler pick() {
        return new One(); // CAUSE: One -> Nothing
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Filler {
    void fill(List<String> out);
}

class One implements Filler {
    public void fill(List<String> out) {
        out.add("one");
    }
}

class Nothing implements Filler {
    public void fill(List<String> out) {
    }
}
