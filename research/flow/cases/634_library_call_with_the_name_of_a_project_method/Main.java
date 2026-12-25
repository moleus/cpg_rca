import java.util.function.Function;
import java.util.stream.Stream;

public class Main {
    public static void main(String[] args) {
        String text = Stream.of(1).map(new Label()).findFirst().get();
        System.out.println(text); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Label implements Function<Integer, String> {
    public String apply(Integer value) {
        return "a"; // CAUSE: "a" -> "b"
    }
}

class Box<X> {
    X value;

    <Y> Box<Y> map(Function<X, Y> code) {
        Box<Y> out = new Box<>();
        out.value = code.apply(value);
        return out;
    }
}
