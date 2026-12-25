public class Main {
    public static void main(String[] args) {
        Node node = new Node(new Color());
        System.out.println("shade=" + node.note().shade()); // LOG
    }
}

interface Note {
    int shade();
}

class Node {
    private final Note note;

    Node(Note note) {
        this.note = note;
    }

    @SuppressWarnings("unchecked")
    <A extends Note> A note() {
        return (A) note;
    }
}

class Color implements Note {
    public int shade() {
        return 8; // CAUSE: 8 -> 9
    }
}

class Shape {
    public int shade(int light) { // NOT
        return light; // EDIT: light -> light + 1
    }
}
