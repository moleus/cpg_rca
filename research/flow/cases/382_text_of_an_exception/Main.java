public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        AppError e = new AppError();
        LOG.info("failed: " + e); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class AppError extends RuntimeException {
    @Override
    public String getMessage() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
