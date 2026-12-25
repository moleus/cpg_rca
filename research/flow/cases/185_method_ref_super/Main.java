import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Child().show();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Base {
    String name() {
        return "base"; // CAUSE: "base" -> "root"
    }
}

class Child extends Base {
    @Override
    String name() { // NOT
        return "child"; // EDIT: "child" -> "kid"
    }

    void show() {
        Supplier<String> parent = super::name;
        Main.LOG.info(parent.get()); // LOG
    }
}
