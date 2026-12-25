import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class RetryLogged {
    private static final Logger log = LoggerFactory.getLogger(RetryLogged.class);

    public void run(int failures) {
        log.info("begin");
        for (int i = 0; i < 3; i++) {
            try {
                attempt(i, failures);
                break;
            } catch (IllegalStateException e) {
                log.warn("failed");
            }
        }
        log.info("end");
    }

    private void attempt(int i, int failures) {
        log.info("attempt");
        if (i < failures) {
            throw new IllegalStateException();
        }
    }
}
