import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class RetryUnchecked {
    private static final Logger log = LoggerFactory.getLogger(RetryUnchecked.class);

    public void run(int failures) {
        log.info("begin");
        for (int i = 0; i < 3; i++) {
            try {
                call(i, failures);
                log.info("accepted");
                break;
            } catch (IllegalStateException e) {
                log.warn("retrying");
            }
        }
        log.info("end");
    }

    private void call(int i, int failures) {
        log.info("calling");
        if (i < failures) {
            throw new IllegalStateException();
        }
        decode(i);
        log.info("received");
    }

    private void decode(int i) {
        Math.abs(i);
        log.debug("decoded");
    }
}
