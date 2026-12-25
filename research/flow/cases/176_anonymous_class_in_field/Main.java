import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();
    static final Supplier<String> NAME = new Supplier<String>() {
        @Override
        public String get() {
            return "a" + suffix();
        }
    };

    public static void main(String[] args) {
        LOG.info(NAME.get()); // LOG
        ping();
    }

    static String suffix() {
        return "x"; // CAUSE: "x" -> "y"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
