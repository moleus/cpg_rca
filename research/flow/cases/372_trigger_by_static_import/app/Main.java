package app;

import static app.Settings.size;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) {
        if (enabled()) {
            int n = size;
        }
        show();
        ping();
    }

    static void show() {
        LOG.info(state); // LOG
    }

    static boolean enabled() {
        return true; // CAUSE: true -> false
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Settings {
    static int size;

    static {
        Main.state = "loaded";
    }
}
