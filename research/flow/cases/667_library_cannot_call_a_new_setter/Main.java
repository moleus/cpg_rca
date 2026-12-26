import java.util.ArrayList;
import java.util.List;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Item> items = new ArrayList<>();
        items.add(new Item());
        int total = 0;
        for (Item item : items) {
            total += item.size();
        }
        LOG.info("total " + total); // LOG
    }
}

class Item implements Cloneable {
    private int count = 3;
    private String label = "a";

    @Override
    public String toString() {
        return "item";
    }

    int size() {
        return count; // CAUSE: return count -> return 0
    }

    public void setLabel(String value) { // NOT
        label = value; // EDIT: = value -> = "b"
    }
}
