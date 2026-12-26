public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        show(new Pair(new Box(), (Box) make()));
        ping();
    }

    static Object make() {
        Box box = new Box();
        fill(box);
        return box;
    }

    static void fill(Box box) {
        box.value = source();
    }

    static int source() {
        return 5; // CAUSE: return 5 -> return 6
    }

    static void show(Object o) {
        switch (o) {
            case Pair(Box left, Box right) -> LOG.info("value " + right.value); // LOG
            default -> {
            }
        }
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Box {
    int value = 1;
}

record Pair(Box left, Box right) {
}
