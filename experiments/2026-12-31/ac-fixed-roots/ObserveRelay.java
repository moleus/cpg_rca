package relay;

public class ObserveRelay {
    public static void main(String[] args) {
        System.err.println("@@relay.Relay.run");
        if (Relay.run(new North(), 0, false) != 1) throw new AssertionError();
        System.err.println("@@relay.Relay.run");
        if (Relay.run(new South(), 1, true) != 1) throw new AssertionError();
        System.err.println("@@relay.Relay.run");
        if (Relay.run(new North(), 3, false) != 0) throw new AssertionError();
        System.err.println("@@relay.Relay.run");
        if (Relay.run(new South(), 21, true) != 21) throw new AssertionError();
        System.err.println("@@relay.Relay.probe");
        if (Relay.probe(6) != 1) throw new AssertionError();
        System.err.println("@@relay.Disk.batch");
        if (Disk.batch() != 3) throw new AssertionError();
        System.err.println("@@relay.Island.ping");
        Island.ping(2);
        System.err.println("@@relay.Alone.pulse");
        Alone.pulse();
    }
}
