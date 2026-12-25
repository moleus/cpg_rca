public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            throw new AppError("a");
        } catch (AppError e) {
            LOG.info(e.getMessage()); // LOG
        }
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class AppError extends RuntimeException {
    AppError(String text) {
        super(decorate(text));
    }

    static String decorate(String text) {
        return text + "!"; // CAUSE: "!" -> "?"
    }
}
