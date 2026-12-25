import java.util.Optional;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String leader = findLeader()
                .map(Main::decorate)
                .orElse("none");
        ping();
        LOG.info("leader=" + leader); // LOG
    }

    static Optional<String> findLeader() {
        String found = null; // CAUSE: = null -> = "b2"
        return Optional.ofNullable(found);
    }

    static String decorate(String id) {
        return "<" + id + ">";
    }

    static void ping() { // NOT
        int n = 1; // EDIT: = 1 -> = 2
    }
}
