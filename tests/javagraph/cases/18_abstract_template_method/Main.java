public class Main {
    public static void main(String[] args) {
        Task task = new CompactionTask();
        System.out.println("result " + task.run()); // LOG
    }
}

abstract class Task {
    private int runs;

    final String run() {
        before();
        return "[" + body() + "]";
    }

    void before() { // NOT
        runs++; // EDIT: runs++ -> runs += 2
    }

    abstract String body();
}

class CompactionTask extends Task {
    @Override
    String body() {
        return "compacted=2"; // CAUSE: =2 -> =0
    }
}
