import java.util.ArrayDeque;
import java.util.Deque;

public class Main {
    public static void main(String[] args) {
        Deque<Renamer> stack = new ArrayDeque<>();
        stack.push(new Renamer("a"));
        System.out.println("name=" + stack.peek().child().name); // LOG
    }
}

class Renamer {
    final String name;

    Renamer(String name) {
        this.name = name;
    }

    Renamer child() {
        return new Renamer(name + "$1"); // CAUSE: "$1" -> "$2"
    }
}

class Tree {
    Tree child() { // NOT
        return this; // EDIT: this -> null
    }
}
