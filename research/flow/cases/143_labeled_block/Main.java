public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String status = "bad";
        check: {
            if (broken()) {
                break check;
            }
            status = "good";
        }
        LOG.info(status); // LOG
        ping();
    }

    static boolean broken() {
        return false; // CAUSE: return false -> return true
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
