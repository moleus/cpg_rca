public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Level level = Level.valueOf(wanted());
        String text = switch (level) {
            case LOW -> "quiet";
            case HIGH -> "loud";
        };
        LOG.info(text); // LOG
        ping();
    }

    static String wanted() {
        return "HIGH"; // CAUSE: "HIGH" -> "LOW"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

enum Level {
    LOW, HIGH
}
