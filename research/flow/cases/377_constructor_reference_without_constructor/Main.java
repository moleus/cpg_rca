import java.util.function.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Supplier<Worker> maker = Worker::new;
        Worker w = maker.get();
        LOG.info(w.work()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Worker {
    String work() {
        return "a"; // CAUSE: "a" -> "b"
    }
}
