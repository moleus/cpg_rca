import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class NestedTry {
    private static final Logger log = LoggerFactory.getLogger(NestedTry.class);

    public void run(int value) {
        log.info("begin");
        try {
            log.info("outer");
            try {
                log.info("inner");
                step(value);
                log.info("inner done");
            } catch (IllegalStateException e) {
                log.warn("inner failed");
                recover(value);
            }
            log.info("outer done");
        } catch (UnsupportedOperationException e) {
            log.error("outer failed");
        }
        log.info("end");
    }

    private void step(int value) {
        Math.abs(value);
        if (value < 3) {
            throw new IllegalStateException();
        }
        log.debug("step");
    }

    private void recover(int value) {
        if (value == 0) {
            throw new UnsupportedOperationException();
        }
        log.info("recovered");
    }
}
