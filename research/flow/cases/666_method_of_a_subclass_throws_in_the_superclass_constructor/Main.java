public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        try {
            new Child();
        } catch (IllegalStateException e) {
            LOG.info("failed " + e.getMessage()); // LOG
        }
    }
}

class Parent {
    Parent() {
        setUp();
    }

    void setUp() {
    }
}

class Child extends Parent {
    Child() {
        super();
        Main.LOG.info("created");
    }

    @Override
    void setUp() {
        throw new IllegalStateException("x1"); // CAUSE: "x1" -> "x2"
    }
}

class Other {
    void setUpOther() { // NOT
        int x = 1; // EDIT: = 1 -> = 2
    }
}
