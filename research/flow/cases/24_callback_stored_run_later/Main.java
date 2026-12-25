public class Main {
    public static void main(String[] args) {
        Scheduler scheduler = new Scheduler();
        register(scheduler);
        scheduler.tick();
        scheduler.fire();
    }

    static void register(Scheduler scheduler) {
        String region = "r-12"; // CAUSE: "r-12" -> "r-13"
        scheduler.onExpire(() -> {
            System.out.println("expired " + region); // LOG
        });
    }
}

class Scheduler {
    private Runnable callback;
    private int ticks;

    void onExpire(Runnable r) {
        this.callback = r; // CAUSE: = r; -> = new Runnable() { public void run() { } };
    }

    void tick() { // NOT
        ticks++; // EDIT: ticks++ -> ticks += 3
    }

    void fire() {
        callback.run();
    }
}
