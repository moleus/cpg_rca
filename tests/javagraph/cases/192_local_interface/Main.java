public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        interface Named {
            String name();
        }
        class Plain implements Named {
            public String name() {
                return "plain"; // CAUSE: "plain" -> "simple"
            }
        }
        Named named = new Plain();
        other(new Tag());
        LOG.info(named.name()); // LOG
        ping();
    }

    static void other(Tag tag) {
        tag.name();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Tag {
    String name() { // NOT
        return "tag"; // EDIT: "tag" -> "t"
    }
}
