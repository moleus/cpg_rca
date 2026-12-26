public class Main {
    static final Logger LOG = new Logger();
    static int last;

    public static void main(String[] args) {
        last = open(new Box());
        spare();
        try {
            again();
        } catch (NullPointerException e) {
            LOG.warn("no box");
        }
    }

    static void again() {
        open(box());
    }

    static Box box() {
        return new Box(); // CAUSE: new Box() -> null
    }

    static Box spare() { // NOT
        return new Box(); // EDIT: new Box() -> null
    }

    static int open(Box box) {
        box.close();
        first();
        return last + 1;
    }

    static void first() {
        second();
    }

    static void second() {
        third();
    }

    static void third() {
        show();
    }

    static void show() {
        LOG.info("last " + last); // LOG
    }
}

class Box {
    void close() {
    }
}
