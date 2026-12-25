public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        show(7);
        ping();
    }

    static void show(Object o) {
        String text = switch (o) {
            case Integer i when i > threshold() -> "big";
            case Integer i -> "small";
            default -> "none";
        };
        LOG.info(text); // LOG
    }

    static int threshold() {
        return 5; // CAUSE: return 5 -> return 9
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
