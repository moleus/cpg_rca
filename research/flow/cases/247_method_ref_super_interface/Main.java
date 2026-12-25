import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Both().show();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Greeting {
    default String hello() {
        return "hello"; // CAUSE: "hello" -> "hi"
    }
}

class Both implements Greeting {
    @Override
    public String hello() { // NOT
        return "own"; // EDIT: "own" -> "mine"
    }

    void show() {
        Supplier<String> parent = Greeting.super::hello;
        Main.LOG.info(parent.get()); // LOG
    }
}
