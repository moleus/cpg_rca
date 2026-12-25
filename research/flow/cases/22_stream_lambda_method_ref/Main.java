import java.util.List;
import java.util.stream.Collectors;

public class Main {
    public static void main(String[] args) {
        List<Replica> replicas = List.of(new Replica(1, 100), new Replica(2, 90), new Replica(3, 100));
        String inSync = replicas.stream()
                .filter(r -> Checks.caughtUp(r))
                .map(Replica::label)
                .collect(Collectors.joining(","));
        replicas.forEach(Checks::touch);
        System.out.println("in sync: " + inSync); // LOG
    }
}

class Replica {
    final int id;
    final long offset;
    int touched;

    Replica(int id, long offset) {
        this.id = id;
        this.offset = offset;
    }

    String label() {
        return "r" + id; // CAUSE: "r" -> "replica-"
    }
}

class Checks {
    static boolean caughtUp(Replica r) {
        return r.offset >= 100; // CAUSE: >= 100 -> >= 90
    }

    static void touch(Replica r) { // NOT
        r.touched = 1; // EDIT: = 1 -> = 2
    }
}
