import java.util.stream.Stream;

public class Main {
    public static void main(String[] args) {
        String all = Stream.of(new Red(), new Blue()).map(x -> x.name()).reduce("", String::concat);
        idle();
        System.out.println(all); // LOG
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Color {
    String name();
}

class Red implements Color {
    public String name() {
        return "red"; // CAUSE: red -> dark
    }
}

class Blue implements Color {
    public String name() {
        return "blue"; // CAUSE: blue -> light
    }
}
