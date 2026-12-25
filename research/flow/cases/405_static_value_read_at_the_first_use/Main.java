public class Main {
    static final Logger LOG = new Logger();
    static String mode = "early";

    public static void main(String[] args) {
        if (enabled()) {
            Cache.touch();
        }
        mode = "late";
        show();
        ping();
    }

    static void show() {
        LOG.info(Cache.name); // LOG
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Cache {
    static String name = Main.mode;

    static void touch() {
    }
}
