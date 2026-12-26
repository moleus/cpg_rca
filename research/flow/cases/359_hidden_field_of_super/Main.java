public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new Child().text()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Parent {
    Left part = new Left();
}

class Child extends Parent {
    Right part = new Right();

    String text() {
        return super.part.label();
    }
}

class Left {
    String label() {
        return "left"; // CAUSE: "left" -> "l"
    }
}

class Right {
    String label() {
        return "right";
    }
}
