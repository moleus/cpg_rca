public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Child child = new Child();
        child.configure();
        child.show();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Base {
    String name = "base";
}

class Child extends Base {
    String name = "child";

    void configure() {
        super.name = "parent"; // CAUSE: "parent" -> "root"
        this.name = "own";
    }

    void show() {
        Main.LOG.info(super.name); // LOG
    }
}
