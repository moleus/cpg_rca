import java.util.HashSet;
import java.util.Set;
import java.util.TreeSet;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Namespace namespace = new Namespace();
        evict(namespace);
        prune(namespace);
        LOG.info("live nodes " + namespace.live()); // LOG
    }

    static void evict(Namespace namespace) {
        namespace.live().remove("dn2"); // CAUSE: "dn2" -> "dn3"
    }

    static void prune(Namespace namespace) { // NOT
        namespace.dead().add("dn0"); // EDIT: "dn0" -> "dn9"
    }
}

class Namespace {
    private final Set<String> live = new TreeSet<>(Set.of("dn1", "dn2", "dn3"));
    private final Set<String> dead = new HashSet<>();

    Set<String> live() {
        return live;
    }

    Set<String> dead() {
        return dead;
    }
}
