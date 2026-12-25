import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Integer> numbers = new Fives();
        int sum = 0;
        for (int x : numbers) {
            sum += x;
        }
        System.out.println(sum); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Fives extends java.util.AbstractList<Integer> {
    public Integer get(int at) {
        return 5; // CAUSE: 5 -> 6
    }

    public int size() {
        return 2; // CAUSE: 2 -> 3
    }
}
