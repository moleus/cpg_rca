abstract class Observer {
    abstract void signal();
}

class Probe {
    static int ticks;
    static final int[] counters = new int[1];
    static void touch() { ticks++; }
    static int[] storage() { return counters; }

    static void update(Observer o) {
        touch();
        storage()[0] = 7;
        o.signal();
    }
}
