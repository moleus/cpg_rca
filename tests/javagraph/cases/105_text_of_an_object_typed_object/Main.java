import java.util.List;

public class Main {
    static String join(List<?> items) {
        StringBuilder out = new StringBuilder();
        for (Object item : items) {
            out.append(item.toString());
        }
        return out.toString();
    }

    public static void main(String[] args) {
        System.out.println("all=" + join(List.of(new Point(1), new Point(2)))); // LOG
    }
}

class Point {
    final int x;

    Point(int x) {
        this.x = x;
    }

    @Override
    public String toString() {
        return "<" + x + ">"; // CAUSE: "<" -> "["
    }

    int twice() { // NOT
        return x * 2; // EDIT: * 2 -> * 3
    }
}
