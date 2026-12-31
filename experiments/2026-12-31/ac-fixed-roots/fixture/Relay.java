package relay;

interface Sink { int store(int n); }

class North implements Sink {
    public int store(int n) { return Counter.even(n); }
}
class South implements Sink {
    public int store(int n) { return Counter.down(n); }
}

// A reachable call cycle and a terminating direct recursion.
class Counter {
    static int even(int n) { return n <= 0 ? 1 : odd(n - 1); }
    static int odd(int n) { return n <= 0 ? 0 : even(n - 1); }
    static int down(int n) { return n <= 0 ? 0 : 1 + down(n - 1); }
}

public class Relay {
    static int run(Sink sink, int rounds, boolean retry) {
        System.err.println("begin");
        int value = sink.store(rounds);
        for (int i = 0; i < rounds; i++) {
            System.err.println("tick");
        }
        if (retry) {
            System.err.println("retry");
        } else {
            System.err.println("commit");
        }
        System.err.println("end");
        return value;
    }
    static int probe(int n) {
        System.err.println("before");
        int value = Counter.even(n);
        System.err.println("after");
        return value;
    }
}

// An independent component. Two different sites emit identical text.
class Disk {
    static int batch() {
        System.err.println("copy");
        int value = size();
        System.err.println("copy");
        System.err.println("sync");
        return value;
    }
    static int size() { return 3; }
}

// No incoming path from a structural root.
class Island {
    static void ping(int n) {
        System.err.println("ping");
        if (n > 0) pong(n - 1);
    }
    static void pong(int n) {
        System.err.println("pong");
        if (n > 0) ping(n - 1);
    }
}

class Alone {
    static void pulse() { System.err.println("alone"); }
}
