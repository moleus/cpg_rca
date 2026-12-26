public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        StringBuilder text = new StringBuilder("v");
        new Source().spare(1);
        new Task().go(new Runnable() {
            public void run() {
                text.append(1);
            }
        }, 5);
        LOG.info("length " + text.length()); // LOG
    }
}

class Task {
    void go(Runnable step, int x) {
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
