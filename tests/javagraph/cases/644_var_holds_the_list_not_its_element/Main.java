import java.util.List;

public class Main {
    public static void main(String[] args) {
        var items = List.of(new Item());
        System.out.println(items.get(0).label()); // LOG
    }
}

class Item {
    Part get(int index) {
        return new Part();
    }

    String label() {
        return "item"; // CAUSE: item -> thing
    }
}

class Part {
    String label() { // NOT
        return "part"; // EDIT: part -> piece
    }
}
