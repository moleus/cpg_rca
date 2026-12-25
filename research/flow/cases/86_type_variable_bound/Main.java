public class Main {
    public static void main(String[] args) {
        Cell cell = new Cell();
        cell.note();
        System.out.println("d=" + nearest(cell, 5)); // LOG
    }

    static <T extends Point<T>> int nearest(T item, int to) {
        return item.distance(to) + 1;
    }
}

interface Point<T> {
    int distance(int to);
}

class Cell implements Point<Cell> {
    int notes;

    @Override
    public int distance(int to) {
        return to * 2; // CAUSE: to * 2 -> to * 3
    }

    void note() { // NOT
        notes++; // EDIT: notes++ -> notes--
    }
}
