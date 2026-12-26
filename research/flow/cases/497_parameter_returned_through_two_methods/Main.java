import java.util.*;

public class Main {
    public static void main(String[] args) {
        List<String> rows = new ArrayList<>();
        List<String> same = Lists.outer(rows);
        fill(same);
        System.out.println("rows " + rows); // LOG
        idle();
    }

    static void fill(List<String> list) {
        list.add("a"); // CAUSE: "a" -> "b"
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Lists {
    static <T> List<T> outer(List<T> list) {
        return inner(1, list);
    }

    static <T> List<T> inner(int depth, List<T> list) {
        List<T> local = list;
        if (depth > 0) {
            return inner(depth - 1, local);
        }
        return local;
    }
}
