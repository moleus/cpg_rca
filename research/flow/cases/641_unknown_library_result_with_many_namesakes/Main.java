import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<Item> items = List.of(new Item());
        System.out.println(items.stream().takeWhile(x -> true).findFirst().get().label()); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Item {
    String label() {
        return "item"; // CAUSE: item -> thing
    }
}

class Shop {
    String label() {
        return "shop";
    }
}

class Depot {
    String label() {
        return "depot";
    }
}

class Yard {
    String label() {
        return "yard";
    }
}

class Cellar {
    String label() {
        return "cellar";
    }
}

class Garage {
    String label() {
        return "garage";
    }
}

class Barn {
    String label() {
        return "barn";
    }
}

class Tower {
    String label() {
        return "tower";
    }
}
