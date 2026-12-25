import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class SameText {
    private static final Logger log = LoggerFactory.getLogger(SameText.class);

    public void run() {
        log.info("begin");
        log.info("saved");
        check();
        log.info("saved");
        log.info("end");
    }

    private void check() {
        log.info("check");
    }
}
