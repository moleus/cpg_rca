package app;

public class Main {
    static final Logger LOG = new Logger();
    static String driver = "none";

    public static void main(String[] args) throws Exception {
        if (enabled()) {
            Class.forName("app.Driver");
        }
        show();
        ping();
    }

    static void show() {
        LOG.info(driver); // LOG
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Driver {
    static {
        Main.driver = "loaded";
    }
}
