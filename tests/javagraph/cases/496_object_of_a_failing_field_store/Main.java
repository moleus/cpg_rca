public class Main {
    public static void main(String[] args) {
        String result = "stored";
        try {
            new Panel().save();
        } catch (RuntimeException e) {
            result = "failed";
        }
        System.out.println(result); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Cell {
    int value;
}

class Panel {
    private final Cell cell = new Cell();

    void save() {
        choose().value = 1;
    }

    Cell choose() {
        return ready() ? cell : null;
    }

    boolean ready() {
        return true; // CAUSE: true -> false
    }
}
