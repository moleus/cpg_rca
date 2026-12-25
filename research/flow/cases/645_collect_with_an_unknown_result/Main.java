import java.util.stream.Collectors;
import java.util.stream.Stream;

public class Main {
    public static void main(String[] args) {
        String text = Stream.of(new Item()).collect(Collectors.collectingAndThen(Collectors.toList(), all -> all.get(0))).label();
        idle();
        System.out.println(text); // LOG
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
