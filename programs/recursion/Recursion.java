import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Recursion {
    private static final Logger log = LoggerFactory.getLogger(Recursion.class);

    public void run(int depth) {
        log.info("begin");
        dive(depth);
        log.info("end");
    }

    private void dive(int depth) {
        log.info("enter");
        if (depth > 0) {
            dive(depth - 1);
        }
        log.info("leave");
    }
}
