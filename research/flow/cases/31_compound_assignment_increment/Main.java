public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Quota quota = new Quota();
        quota.charge(10);
        quota.retry();
        quota.audit();
        LOG.info("used=" + quota.used + " retries=" + quota.retries); // LOG
    }
}

class Quota {
    int used = 1;
    int retries;
    int audits;

    void charge(int bytes) {
        used += bytes; // CAUSE: += bytes -> -= bytes
    }

    void retry() {
        retries++; // CAUSE: retries++ -> retries += 2
    }

    void audit() { // NOT
        audits++; // EDIT: audits++ -> audits--
    }
}
