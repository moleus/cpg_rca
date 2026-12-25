public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Shape s = new Circle();
        LOG.info(s.name()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Shape {
    @SuppressWarnings("static-access")
    String name() {
        return "shape";
    }
}

class Circle extends Shape {
    String name() {
        return "circle"; // CAUSE: "circle" -> "c"
    }
}
