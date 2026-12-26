import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Parcel().weight();
        Box box = new Box(new ArrayList<>());
        box.rows().add(new ArrayList<>());
        box.rows().get(0).add(new Item());
        var item = box.rows().get(0).get(0);
        LOG.info("weight " + item.weight()); // LOG
    }
}

record Box(List<List<Item>> rows) {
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
