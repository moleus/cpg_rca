public class Main {
    static final Logger LOG = new Logger();
    int visits;

    public static void main(String[] args) {
        new Main().run();
    }

    void run() {
        touch();
        LOG.info("code " + last(this, this, this).clone()[1].code()); // LOG
    }

    @SafeVarargs
    static <T> T[] last(T first, T... others) {
        return others;
    }

    int code() {
        return 7; // CAUSE: 7 -> 8
    }

    void touch() { // NOT
        visits = 1; // EDIT: 1 -> 2
    }
}
