import java.util.ArrayList;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Box box = new Box();
        box.items = new ArrayList<>();
        box.items.add(new Item());
        new Parcel().weight();
        LOG.info("weight " + box.items.get(0).weight()); // LOG
    }
}

class Item {
    int weight() {
        return 7; // CAUSE: 7 -> 8
    }
}

class Parcel {
    int weight() { // NOT
        return 1; // EDIT: 1 -> 2
    }
}
