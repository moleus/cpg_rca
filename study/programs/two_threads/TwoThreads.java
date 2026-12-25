import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class TwoThreads {
    private static final Logger log = LoggerFactory.getLogger(TwoThreads.class);

    public void run() throws InterruptedException {
        log.info("begin");
        Thread a = new Thread(this::work);
        Thread b = new Thread(this::work);
        a.start();
        b.start();
        a.join();
        b.join();
        log.info("end");
    }

    private void work() {
        log.info("take");
        Thread.yield();
        log.info("process");
        Thread.yield();
        log.info("done");
    }
}
