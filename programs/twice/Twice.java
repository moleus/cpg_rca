import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Twice {
    private static final Logger log = LoggerFactory.getLogger(Twice.class);

    public void run() {
        log.info("begin");
        step();
        step();
        log.info("end");
    }

    private void step() {
        log.info("step");
    }
}
