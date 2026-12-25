import java.util.HashMap;
import java.util.Map;

public class Main {
    public static void main(String[] args) {
        Bootstrap.registerCodec();
        Bootstrap.registerAuth();
        System.out.println("codec " + Registry.getInstance().lookup("codec").name()); // LOG
    }
}

interface Component {
    String name();
}

class Registry {
    private static final Registry INSTANCE = new Registry();
    private final Map<String, Component> components = new HashMap<>();

    static Registry getInstance() {
        return INSTANCE;
    }

    void register(String key, Component component) {
        components.put(key, component);
    }

    Component lookup(String key) {
        return components.get(key);
    }
}

class Bootstrap {
    static void registerCodec() {
        Registry.getInstance().register("codec", () -> "snappy"); // CAUSE: "snappy" -> "zstd"
    }

    static void registerAuth() { // NOT
        Registry.getInstance().register("auth", () -> "sasl"); // EDIT: "sasl" -> "none"
    }
}
