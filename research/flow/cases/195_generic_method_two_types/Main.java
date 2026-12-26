public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        String name = pick(flag(), new Circle(), new Square()).name();
        LOG.info(name); // LOG
        ping();
    }

    static <T> T pick(boolean first, T a, T b) {
        return first ? a : b;
    }

    static boolean flag() {
        return false;
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Shape {
    String name();
}

class Circle implements Shape {
    public String name() {
        return "circle";
    }
}

class Square implements Shape {
    public String name() {
        return "square"; // CAUSE: "square" -> "box"
    }
}
