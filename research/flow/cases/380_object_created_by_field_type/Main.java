import java.lang.reflect.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) throws Exception {
        Config c = new Config();
        Injector.fill(c);
        LOG.info(c.store.name()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Injector {
    static void fill(Object target) throws Exception {
        for (Field f : target.getClass().getDeclaredFields()) {
            f.setAccessible(true);
            f.set(target, f.getType().getDeclaredConstructor().newInstance());
        }
    }
}

class Config {
    Store store;
}

class Store {
    String name() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
