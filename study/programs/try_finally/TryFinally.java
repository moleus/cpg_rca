import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class TryFinally {
    private static final Logger log = LoggerFactory.getLogger(TryFinally.class);

    public void run(int value) {
        log.info("begin");
        try {
            try {
                prepare();
                log.info("prepared");
                work(value);
                log.info("worked");
            } finally {
                log.info("cleanup");
            }
        } catch (IllegalArgumentException e) {
            log.warn("rejected");
        }
        log.info("end");
    }

    private void prepare() {
        log.info("preparing");
    }

    private void work(int value) {
        if (value < 2) {
            throw new IllegalArgumentException();
        }
        Math.abs(value);
        log.info("working");
    }
}
