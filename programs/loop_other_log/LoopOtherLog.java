import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class LoopOtherLog {
    private static final Logger log = LoggerFactory.getLogger(LoopOtherLog.class);

    public void run(int n) {
        log.info("begin");
        for (int i = 0; i < n; i++) {
            log.info("iteration");
            step();
        }
        log.info("end");
    }

    private void step() {
        log.info("step");
    }
}
