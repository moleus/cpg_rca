import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class DivLoop {
    private static final Logger log = LoggerFactory.getLogger(DivLoop.class);

    public void run(int[] divisors) {
        log.info("begin");
        for (int divisor : divisors) {
            try {
                log.info("item");
                int share = ratio(100, divisor);
                log.info("ratio {}", share);
            } catch (RuntimeException e) {
                log.warn("skipped");
            }
        }
        log.info("end");
    }

    private int ratio(int total, int divisor) {
        log.debug("dividing");
        int result = total / divisor;
        log.debug("divided");
        return result;
    }
}
