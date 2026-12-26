import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<String> a = new ArrayList<>();
        List<String> b = a;
        List<String> c = b;
        List<String> d = c;
        List<String> e = d;
        List<String> f = e;
        f.add(source());
        LOG.info("" + a); // LOG
        ping();
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
