public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        int size = switch (kind()) {
            case 1 -> {
                Box box = new Box();
                fill(box);
                yield box.value;
            }
            default -> 0;
        };
        LOG.info("size " + size); // LOG
        ping();
    }

    static int kind() {
        return 1;
    }

    static void fill(Box box) {
        box.value = source();
    }

    static int source() {
        return 5; // CAUSE: return 5 -> return 6
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Box {
    int value = 1;
}
