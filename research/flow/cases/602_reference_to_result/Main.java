import java.util.function.Supplier;

public class Main {
    public static void main(String[] args) {
        Supplier<String> label = open()::label;
        System.out.println("label " + label.get()); // LOG
        idle();
    }

    static Item open() {
        return new Item("a"); // CAUSE: "a" -> "b"
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    private final String name;

    Item(String name) {
        this.name = name;
    }

    String label() {
        return name;
    }
}
