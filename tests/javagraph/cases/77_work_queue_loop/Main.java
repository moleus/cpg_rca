import java.util.ArrayDeque;
import java.util.Deque;

public class Main {
    static final Logger LOG = new Logger();
    static final Deque<Job> JOBS = new ArrayDeque<>();
    static long done;
    static int polls;

    public static void main(String[] args) {
        submit();
        drain();
        LOG.info("done=" + done); // LOG
    }

    static void submit() {
        JOBS.add(new Job(3)); // CAUSE: new Job(3) -> new Job(4)
        JOBS.add(new Job(5));
    }

    static void drain() {
        Job job;
        while ((job = JOBS.poll()) != null) {
            done += job.cost;
            metric();
            if (job.cost == 5) {
                requeue();
            }
        }
    }

    static void requeue() {
        JOBS.add(new Job(1)); // CAUSE: new Job(1) -> new Job(2)
    }

    static void metric() { // NOT
        polls++; // EDIT: polls++ -> polls--
    }
}

class Job {
    final int cost;

    Job(int cost) {
        this.cost = cost;
    }
}
