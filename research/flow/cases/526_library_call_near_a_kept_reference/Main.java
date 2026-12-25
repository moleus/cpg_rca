import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.stream.Stream;

public class Main {
    public static void main(String[] args) {
        Window window = new Window();
        Supplier<Integer> size = window::size;
        boolean found = Stream.of(size.get(), 0).anyMatch(new Large());
        System.out.println(found); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Large implements Predicate<Integer> {
    public boolean test(Integer value) {
        return value > 5; // CAUSE: > 5 -> > 50
    }
}

class Window {
    int size() {
        return 9;
    }
}
