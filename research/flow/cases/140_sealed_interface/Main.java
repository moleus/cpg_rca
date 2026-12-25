public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Shape shape = pick();
        LOG.info("area " + shape.area()); // LOG
        ping();
    }

    static Shape pick() {
        return new Square(2); // CAUSE: (2) -> (3)
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

sealed interface Shape permits Square, Circle {
    int area();
}

record Square(int side) implements Shape {
    public int area() {
        return side * side; // CAUSE: side * side -> side + side + side
    }
}

record Circle(int radius) implements Shape {
    public int area() {
        return 3 * radius * radius;
    }
}
