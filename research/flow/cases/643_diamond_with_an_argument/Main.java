import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

public class Main {
    public static void main(String[] args) {
        String first = new HashMap<>(Map.of("a", new Item())).entrySet().iterator().next().getValue().label();
        List<Part> parts = List.of(new Part());
        String second = Stream.of(parts).flatMap(List::stream).findFirst().get().text();
        idle();
        System.out.println(first + second); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String label() {
        return "item"; // CAUSE: item -> thing
    }
}

class Part {
    String text() {
        return "part"; // CAUSE: part -> piece
    }
}
