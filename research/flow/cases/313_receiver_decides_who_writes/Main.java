public class Main {
    static final Logger LOG = new Logger();
    static String last = "none";

    public static void main(String[] args) {
        Shape s = pick();
        s.draw();
        LOG.info(last); // LOG
        ping();
    }

    static Shape pick() {
        return new Circle(); // CAUSE: Circle -> Square
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Shape {
    void draw();
}

class Circle implements Shape {
    public void draw() {
        Main.last = "circle";
    }
}

class Square implements Shape {
    public void draw() {
    }
}
