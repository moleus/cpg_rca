import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class NpeHelper {
    private static final Logger log = LoggerFactory.getLogger(NpeHelper.class);

    private final java.util.Map<String, String> names = new java.util.HashMap<>();

    public void run(String key) {
        names.put("a", "alpha");
        names.put("b", "beta");
        log.info("begin");
        try {
            String name = names.get(key);
            log.info("found");
            int size = length(name);
            log.info("length {}", size);
        } catch (RuntimeException e) {
            log.error("request failed");
        }
        log.info("end");
    }

    private int length(String name) {
        log.debug("measuring");
        int size = name.length();
        log.debug("measured");
        return size;
    }
}
