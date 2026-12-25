import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Square> squares = new ArrayList<>();
        squares.add(new Square());
        show(squares);
        other(new Tag());
        ping();
    }

    static void show(List<? extends Shape> shapes) {
        for (Shape s : shapes) {
            LOG.info(s.label()); // LOG
        }
    }

    static void other(Tag tag) {
        tag.label();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Shape {
    String label();
}

class Square implements Shape {
    public String label() {
        return "square"; // CAUSE: "square" -> "box"
    }
}

class Tag {
    String label() { // NOT
        return "tag"; // EDIT: "tag" -> "t"
    }
}
