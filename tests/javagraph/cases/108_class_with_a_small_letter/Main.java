public class Main {
    public static void main(String[] args) {
        System.out.println("first=" + table.VALUES[0]); // LOG
    }

    private static class table {
        static final int[] VALUES;

        static {
            VALUES = Literals.load();
        }
    }
}

class Literals {
    static int[] load() {
        return new int[] {6, 7}; // CAUSE: 6 -> 5
    }

    static int size() { // NOT
        return 2; // EDIT: 2 -> 3
    }
}
