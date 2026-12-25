import java.util.ArrayList;

public class Main {
    public static void main(String[] args) {
        var sizes = new ArrayList<Integer>();
        sizes.add(5);
        fill(sizes);
        var total = 0;
        var count = 0;
        for (var size : sizes) {
            total += size;
            count = bump(count);
        }
        System.out.println("total=" + total); // LOG
    }

    static void fill(ArrayList<Integer> target) {
        target.add(8); // CAUSE: add(8) -> add(9)
    }

    static int bump(int value) { // NOT
        return value + 1; // EDIT: + 1 -> + 2
    }
}
