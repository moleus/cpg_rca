package app;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws Exception {
        Object o = Class.forName("app.Plugin").getDeclaredConstructor().newInstance();
        LOG.info(((Plugin) o).name()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Plugin {
    final String name = Names.first();

    String name() {
        return name;
    }
}

class Names {
    static String first() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
