public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String text = switch (find()) {
            case "a" -> "first";
            case null, default -> "missing";
        };
        LOG.info(text); // LOG
        ping();
    }

    static String find() {
        return "a"; // CAUSE: return "a" -> return null
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
