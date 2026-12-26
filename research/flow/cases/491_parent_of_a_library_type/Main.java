import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ForkJoinTask;
import java.util.concurrent.RecursiveTask;

public class Main {
    public static void main(String[] args) {
        int sum = new ForkJoinPool(1).invoke(Tasks.make());
        System.out.println("sum " + sum); // LOG
    }
}

class Tasks {
    static ForkJoinTask<Integer> make() {
        return new Sum();
    }
}

class Sum extends RecursiveTask<Integer> {
    static int runs;

    @Override
    protected Integer compute() {
        count();
        return Limits.size();
    }

    static void count() { // NOT
        runs++; // EDIT: runs++ -> runs--
    }
}

class Limits {
    static int size() {
        return 4; // CAUSE: 4 -> 5
    }
}
