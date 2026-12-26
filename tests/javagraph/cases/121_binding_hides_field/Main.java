public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Screen screen = new Screen();
        screen.prepare();
        screen.show(new Label("seen")); // CAUSE: "seen" -> "shown"
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Label {
    String text;

    Label(String text) {
        this.text = text;
    }
}

class Other {
    String text = "unused";
}

class Screen {
    private Other item = new Other();

    void prepare() { // NOT
        item.text = "hidden"; // EDIT: "hidden" -> "gone"
    }

    void show(Object o) {
        if (o instanceof Label item) {
            Main.LOG.info(item.text); // LOG
        }
    }
}
