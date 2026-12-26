public class Main {
    public static void main(String[] args) {
        try {
            new Table().set();
        } catch (RuntimeException e) {
            String text = e.getMessage();
            System.out.println("failed: " + text); // LOG
        }
    }
}

class Table {
    private final int[] cells = new int[2];
    private int unused;

    void set() {
        cells[position()] = 1;
    }

    int position() {
        return 5; // CAUSE: 5 -> 6
    }

    int other() { // NOT
        return unused + 1; // EDIT: 1 -> 2
    }
}
