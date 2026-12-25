import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class Control {
    private static final Logger log = LoggerFactory.getLogger(Control.class);

    public void run(boolean ok) {
        log.info("begin");
        prepare();
        if (ok) {
            commit();
        } else {
            rollback();
        }
        log.info("end");
    }

    private void prepare() {
        log.info("prepare");
    }

    private void commit() {
        log.info("commit");
    }

    private void rollback() {
        log.info("rollback");
    }
}
