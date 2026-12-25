import java.util.HashMap;
import java.util.Map;

public class Main {
    public static void main(String[] args) {
        Map<String, String> values = new HashMap<>();
        new Job(values).run();
        System.out.println(values.get("k")); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Job {
    final Map<String, String> target;

    Job(Map<String, String> target) {
        this.target = target;
    }

    void run() {
        fill(target);
    }

    static void fill(Map<String, String> map) {
        map.put("k", "a"); // CAUSE: "a" -> "b"
    }
}
