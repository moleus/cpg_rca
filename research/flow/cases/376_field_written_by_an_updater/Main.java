import java.util.concurrent.atomic.*;

public class Main {
    static final Logger LOG = new Logger();
    static final AtomicReferenceFieldUpdater<Main, String> STATE = AtomicReferenceFieldUpdater.newUpdater(Main.class, String.class, "state");
    volatile String state = "none";

    public static void main(String[] args) {
        Main m = new Main();
        m.fill();
        m.show();
        ping();
    }

    void fill() {
        STATE.set(this, source());
    }

    void show() {
        LOG.info(state); // LOG
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
