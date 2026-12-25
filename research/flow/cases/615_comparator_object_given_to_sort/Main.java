import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Integer> numbers = new ArrayList<>(List.of(1, 2));
        Collections.sort(numbers, new Order());
        System.out.println(numbers.get(0)); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Order implements Comparator<Integer> {
    public int compare(Integer a, Integer b) {
        return a - b; // CAUSE: a - b -> b - a
    }
}
