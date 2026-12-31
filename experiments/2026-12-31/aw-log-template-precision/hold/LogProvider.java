import java.util.logging.Logger;
import org.slf4j.LoggerFactory;

public final class LogProvider {
    static final Logger SYS = Logger.getLogger("archive.31");
    static final org.slf4j.Logger LOG = LoggerFactory.getLogger("archive.32");

    static void check(int n) { if (n == 0) throw new IllegalArgumentException(); }

    static void saved(long id, boolean ok) {
        check(11);
        SYS.info("Archive #" + id + " saved=" + ok);
    }
    static void moved(String name, int count) {
        check(12);
        System.err.println("Moved [" + name + "] x" + count + " to /a+b.");
    }
    static void received(String tag) {
        check(13);
        LOG.info("Batch '{}' received", tag);
    }
    static void literal(int n) {
        check(14);
        LOG.info("Literal \\\\{} pending", n);
    }
    static void problem(Exception failure) {
        check(15);
        System.err.println("Read failed [" + failure.getMessage() + "]");
    }
    static void joined(int a, int b) {
        check(16);
        System.err.println("Tuple " + a + b + " processed.");
    }
    static void plus(int a, int b) {
        check(17);
        System.err.println("Sum " + (a + b) + " ok");
    }
    static void repeatA(int id) {
        check(18);
        System.err.println("Retry " + id + " queued.");
    }
    static void repeatB(int id) {
        check(19);
        SYS.info("Retry " + id + " queued.");
    }
    static void repeatC(int id) {
        check(20);
        LOG.info("Retry {} queued.", id);
    }
    static void boxed(Integer id) {
        check(21);
        System.err.println("Optional #" + id + " done");
    }
    static void braces() {
        check(22);
        SYS.info("Expect {} for 44.");
    }
    static void only(String text) {
        check(23);
        LOG.info("{}", text);
    }
}
