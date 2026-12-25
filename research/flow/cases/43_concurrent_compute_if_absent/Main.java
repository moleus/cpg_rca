import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Pool pool = new Pool();
        pool.connection("dn1");
        pool.miss("dn2");
        LOG.info("got " + pool.connection("dn1")); // LOG
    }
}

class Pool {
    private final Map<String, String> open = new ConcurrentHashMap<>();
    private final Map<String, Integer> misses = new ConcurrentHashMap<>();

    String connection(String host) {
        return open.computeIfAbsent(host, this::dial);
    }

    String dial(String host) {
        return "conn:" + host + ":9866"; // CAUSE: ":9866" -> ":50010"
    }

    void miss(String host) { // NOT
        misses.merge(host, 1, Integer::sum); // EDIT: host, 1 -> host, 2
    }
}
