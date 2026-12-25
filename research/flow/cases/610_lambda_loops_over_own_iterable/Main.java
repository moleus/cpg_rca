import java.util.Iterator;
import java.util.function.Supplier;

public class Main {
    public static void main(String[] args) {
        System.out.println(make().get()); // LOG
        idle();
    }

    static Supplier<Integer> make() {
        return () -> {
            int sum = 0;
            for (int x : new Two()) {
                sum += x;
            }
            return sum;
        };
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Two implements Iterable<Integer> {
    public Iterator<Integer> iterator() {
        return new Iterator<>() {
            int at;

            public boolean hasNext() {
                return at < 2; // CAUSE: < 2 -> < 3
            }

            public Integer next() {
                at++;
                return 5;
            }
        };
    }
}
