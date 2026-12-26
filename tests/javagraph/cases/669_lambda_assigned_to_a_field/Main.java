public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Task task = new Task();
        task.prepare();
        task.rename("second");
        task.go(5);
    }

    static void show() {
        LOG.info("shown"); // LOG
    }
}

class Task {
    private Runnable step;
    private String name = "first";

    void prepare() {
        step = () -> Main.show();
    }

    void go(int x) {
        if (x > 3) { // CAUSE: x > 3 -> x > 9
            step.run();
        }
    }

    void rename(String to) { // NOT
        name = to; // EDIT: to -> to + "!"
    }
}
