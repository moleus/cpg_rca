import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> live = new ArrayList<>();
        seed(live);
        List<String> snapshot = new ArrayList<>(live);
        grow(live);
        System.out.println("snapshot=" + snapshot); // LOG
    }

    static void seed(List<String> target) {
        target.add("a"); // CAUSE: "a" -> "b"
    }

    static void grow(List<String> target) { // NOT
        target.add("z"); // EDIT: "z" -> "y"
    }
}
