import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class RetrySilent {
    private static final Logger log = LoggerFactory.getLogger(RetrySilent.class);

    public void run(int failures) {
        log.info("begin");
        for (int i = 0; i < 3; i++) {
            try {
                attempt(i, failures);
                break;
            } catch (IllegalStateException e) {
                failures += 0;
            }
        }
        log.info("end");
    }

    private void attempt(int i, int failures) {
        log.info("attempt");
        if (i < failures) {
            throw new IllegalStateException();
        }
    }
}
