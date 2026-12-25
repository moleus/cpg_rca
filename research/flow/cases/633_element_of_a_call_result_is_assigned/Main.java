public class Main {
    public static void main(String[] args) {
        Row row = new Row();
        row.cells()[0] = first();
        System.out.println(row.cells[0]); // LOG
        idle();
    }

    static String first() {
        return "a"; // CAUSE: "a" -> "b"
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Row {
    final String[] cells = {"x", "y"};

    String[] cells() {
        return cells;
    }
}
