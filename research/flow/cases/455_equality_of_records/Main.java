import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Row a = new Row(List.of(new Cell()));
        Row b = new Row(List.of(new Cell()));
        LOG.info(String.valueOf(a.equals(b))); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

record Row(List<Cell> cells) {
}

class Cell {
    @Override
    public boolean equals(Object other) {
        return true; // CAUSE: true -> false
    }
}
