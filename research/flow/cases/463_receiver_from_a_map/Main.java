import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    static final Map<String, Job> JOBS = new HashMap<>();

    public static void main(String[] args) {
        JOBS.put("a", new Quiet());
        JOBS.put("b", new Loud());
        JOBS.get(key()).run();
        ping();
    }

    static String key() {
        return "b"; // CAUSE: "b" -> "a"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Job {
    void run();
}

class Quiet implements Job {
    public void run() {
    }
}

class Loud implements Job {
    public void run() {
        Main.LOG.info("loud"); // LOG
    }
}
