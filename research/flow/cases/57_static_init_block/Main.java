import java.util.HashMap;
import java.util.Map;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Codes.reset();
        LOG.info("error 6 is " + Codes.name(6)); // LOG
    }
}

class Codes {
    private static final Map<Integer, String> NAMES = new HashMap<>();
    private static int resets;

    static {
        NAMES.put(6, "NOT_LEADER"); // CAUSE: "NOT_LEADER" -> "OFFSET_MOVED"
    }

    static String name(int code) {
        return NAMES.get(code);
    }

    static void reset() { // NOT
        resets++; // EDIT: resets++ -> resets--
    }
}
