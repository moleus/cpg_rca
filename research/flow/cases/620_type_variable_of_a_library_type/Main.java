import java.util.Map;

public class Main {
    public static void main(String[] args) {
        System.out.println(Table.show(both(Map.of("a", 1), Map.of("b", 2)))); // LOG
        idle();
    }

    @SafeVarargs
    static <T> T[] both(T... items) {
        return items;
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Table implements Comparable<Table> {
    public int compareTo(Table other) {
        return 0;
    }

    static String show(Map<String, Integer>[] rows) {
        return "rows " + rows.length; // CAUSE: "rows " -> "lines "
    }
}
