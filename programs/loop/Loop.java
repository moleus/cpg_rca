import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Loop {
    private static final Logger log = LoggerFactory.getLogger(Loop.class);

    public void run(int n) {
        log.info("begin");
        for (int i = 0; i < n; i++) {
            step();
        }
        log.info("end");
    }

    private void step() {
        log.info("step");
    }
}
