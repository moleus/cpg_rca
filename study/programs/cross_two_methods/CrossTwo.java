import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class CrossTwo {
    private static final Logger log = LoggerFactory.getLogger(CrossTwo.class);

    public void run(int value) {
        log.info("begin");
        try {
            first(value);
        } catch (IllegalStateException e) {
            log.error("failed");
        }
        log.info("end");
    }

    private void first(int value) {
        log.info("first");
        second(value);
        log.info("first done");
    }

    private void second(int value) {
        third(value);
        log.info("second done");
    }

    private void third(int value) {
        Math.abs(value);
        if (value == 0) {
            throw new IllegalStateException();
        }
        log.info("third done");
    }
}
