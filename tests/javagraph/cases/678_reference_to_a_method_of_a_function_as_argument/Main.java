public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Runnable key = () -> {
            LOG.info("run"); // LOG
        };
        new Source().spare(1);
        Task task = new Task();
        task.keep(key::run);
        task.go(5);
    }
}

class Task {
    private Runnable step;

    void keep(Runnable code) {
        step = code;
    }

    void go(int x) {
        if (x > 3) { // CAUSE: x > 3 -> x > 9
            step.run();
        }
    }
}

class Source {
    int spare(int x) { // NOT
        return x; // EDIT: x -> x + 1
    }
}
