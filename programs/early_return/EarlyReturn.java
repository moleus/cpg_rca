import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class EarlyReturn {
    private static final Logger log = LoggerFactory.getLogger(EarlyReturn.class);

    public void run(int first, int second) {
        log.info("begin");
        item(first);
        item(second);
        log.info("end");
    }

    private void item(int value) {
        if (value < 0) {
            return;
        }
        log.info("item");
    }
}
