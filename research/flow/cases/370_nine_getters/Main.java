import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Box9 box = new Box9();
        fill(box);
        show(box);
        ping();
    }

    static void fill(Box box) {
        box.items().add(source());
    }

    static void show(Box9 box) {
        LOG.info("" + box.own); // LOG
    }

    static String source() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

abstract class Box {
    abstract List<String> items();
}

class Box1 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box2 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box3 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box4 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box5 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box6 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box7 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box8 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
class Box9 extends Box { List<String> own = new ArrayList<>(); List<String> items() { return own; } }
