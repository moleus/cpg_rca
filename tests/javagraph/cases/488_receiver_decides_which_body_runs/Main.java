public class Main {
    public static void main(String[] args) {
        Machine machine = new Machine();
        machine.start();
        machine.step();
        machine.count();
    }
}

class Machine {
    static int idle;
    private State state = new Idle();
    private int steps;

    void start() {
        state = Config.first();
    }

    void step() {
        state.run();
    }

    void count() { // NOT
        steps++; // EDIT: steps++ -> steps--
    }
}

abstract class State {
    abstract void run();
}

class Busy extends State {
    void run() {
        System.out.println("busy"); // LOG
    }
}

class Idle extends State {
    void run() {
        Machine.idle++;
    }
}

class Config {
    static State first() {
        return new Busy(); // CAUSE: new Busy() -> new Idle()
    }
}
