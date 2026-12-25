public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Lease lease = new Lease();
        try {
            lease.work();
        } catch (RuntimeException e) {
            lease.failures++;
        }
        LOG.info("holder=" + lease.holder); // LOG
    }
}

class Lease {
    String holder = "none";
    int failures;
    int attempts;

    void work() {
        holder = "me";
        try {
            attempt();
        } finally {
            release();
        }
    }

    void attempt() { // NOT
        attempts++; // EDIT: attempts++ -> attempts += 2
    }

    void release() {
        holder = "released"; // CAUSE: "released" -> "free"
    }
}
