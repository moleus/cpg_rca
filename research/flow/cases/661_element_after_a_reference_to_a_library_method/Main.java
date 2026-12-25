import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Box> boxes = List.of(new Box());
        LOG.info("v " + load(boxes.stream().map(List::of).findFirst().get().get(0))); // LOG
    }

    static int load(Box box) {
        return box.size(); // CAUSE: box.size() -> 0
    }

    static int load(String text) {
        return 7;
    }
}

class Box {
    int size() {
        return 3;
    }
}

class Cell {
    String get(int index) {
        return "cell";
    }
}

class Other {
    int size() { // NOT
        return 9; // EDIT: return 9 -> return 8
    }
}
