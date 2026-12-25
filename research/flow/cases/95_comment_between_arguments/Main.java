public class Main {
    public static void main(String[] args) {
        Table t = new Table(3, // rows
                4 /* columns */);
        System.out.println("cells=" + t.cells); // LOG
    }
}

class Table {
    int cells;
    int volume;

    Table(int rows, int columns) {
        cells = rows * columns; // CAUSE: rows * columns -> rows + columns
    }

    Table(int rows, int columns, int depth) { // NOT
        volume = rows * columns * depth; // EDIT: * depth -> + depth
    }
}
