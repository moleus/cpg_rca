import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class LogProvider {
    static final Logger LOG = LoggerFactory.getLogger("worker.17");
    static final Logger ALT = LoggerFactory.getLogger("worker.24");

    // A real internal call makes these roots visible to EntrypointDetector.
    static void validate(int n) { if (n < 0) throw new IllegalArgumentException(); }

    static void copied(int count, String dest) {
        validate(1);
        System.err.println("Copied " + count + " rows to " + dest + ".");
    }
    static void switchMode(boolean enabled) {
        validate(2);
        System.err.println("Cache enabled=" + enabled + " (local)");
    }
    static void quoted(String name) {
        validate(3);
        System.err.println("Read \"" + name + "\" from C:\\temp.");
    }
    static void parse(String s) {
        validate(4);
        try {
            Integer.parseInt(s);
        } catch (NumberFormatException err) {
            System.err.println("Rejected " + s + " because " + err.getMessage());
        }
    }
    static void primary(long item) {
        validate(5);
        LOG.info("Queue {} ready", item);
    }
    static void secondary(long item) {
        validate(6);
        ALT.info("Queue {} ready", item);
    }
    static void audit(int item, String tag) {
        validate(7);
        LOG.info("Item {} has tag [{}]", item, tag);
    }
    static void escaped(int index) {
        validate(8);
        LOG.info("Marker \\{} at {}.", index);
    }
    static void plain() {
        validate(9);
        System.err.println("Phase 12 complete.");
    }
    static void arbitrary(Object value) {
        validate(10);
        System.err.println("Value " + value + " recorded");
    }
}
