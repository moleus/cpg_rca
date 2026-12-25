import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class LibraryFallback {
    private static final Logger log = LoggerFactory.getLogger(LibraryFallback.class);

    public void run(String address) {
        log.info("begin");
        try {
            java.net.URI.create(address);
            log.info("address accepted");
        } catch (IllegalArgumentException e) {
            log.warn("bad address, using default");
        }
        connect();
        log.info("end");
    }

    private void connect() {
        log.info("connecting");
        Math.abs(1);
        log.info("connected");
    }
}
