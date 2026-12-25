public class Main {
    static final Logger LOG = new Logger();

    interface Watcher {
        String describe();
    }

    public static void main(String[] args) {
        Watcher watcher = watch(path());
        unrelated();
        LOG.info(watcher.describe()); // LOG
    }

    static String path() {
        return "/brokers/ids"; // CAUSE: "/brokers/ids" -> "/brokers/seq"
    }

    static Watcher watch(String path) {
        int depth = 2; // CAUSE: = 2 -> = 3
        return new Watcher() {
            @Override
            public String describe() {
                return path + " depth " + depth;
            }
        };
    }

    static void unrelated() { // NOT
        StringBuilder sb = new StringBuilder("x");
        sb.reverse(); // EDIT: sb.reverse() -> sb.append(1)
    }
}
