import java.util.HashMap;
import java.util.Map;

public class Main {
    static final Map<String, Integer> LIMITS = new HashMap<>();

    public static void main(String[] args) throws Exception {
        load("Plugin");
        System.out.println("limits=" + LIMITS); // LOG
    }

    static void load(String name) throws Exception {
        Class.forName(name);
    }
}

class Plugin {
    static int calls;

    static {
        Main.LIMITS.put("plugin", limit());
    }

    static int limit() {
        return 12; // CAUSE: 12 -> 13
    }

    static void count() { // NOT
        calls++; // EDIT: calls++ -> calls--
    }
}
