public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int code = errorCode();
        String text = switch (code) {
            case 1 -> "NOT_LEADER";
            case 2 -> "FENCED";
            default -> fallback();
        };
        count(code);
        LOG.error("fetch failed: " + text); // LOG
    }

    static int errorCode() {
        return 2; // CAUSE: return 2 -> return 1
    }

    static String fallback() { // NOT
        return "UNKNOWN"; // EDIT: "UNKNOWN" -> "OTHER"
    }

    static void count(int code) { // NOT
        int total = code; // EDIT: = code -> = code + 1
    }
}
