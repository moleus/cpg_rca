package app;

import java.beans.Beans;

public class Main {
    static final Logger LOG = new Logger();
    static String state = "none";

    public static void main(String[] args) throws Exception {
        if (enabled()) {
            Beans.instantiate(Main.class.getClassLoader(), "app.Plugin");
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
