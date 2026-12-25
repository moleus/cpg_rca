import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Shelf> shelves = new ArrayList<>();
        shelves.add(new Shelf());
        ping();
        LOG.info("n " + Collections.unmodifiableList(shelves).get(0).take()); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Shelf {
    int take() {
        return 1; // CAUSE: return 1 -> return 9
    }
}

class Heap1 {
    int take() { return 1; }
}

class Heap2 {
    int take() { return 2; }
}

class Heap3 {
    int take() { return 3; }
}

class Heap4 {
    int take() { return 4; }
}

class Heap5 {
    int take() { return 5; }
}

class Heap6 {
    int take() { return 6; }
}

class Heap7 {
    int take() { return 7; }
}
