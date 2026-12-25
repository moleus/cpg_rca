public class Main {
    public static void main(String[] args) {
        Client client = new Client();
        client.ping();
        System.out.println("timeout=" + client.effectiveTimeout()); // LOG
    }
}

class Defaults {
    static final int BASE_TIMEOUT_MS = 2000; // CAUSE: 2000 -> 100
}

class Client {
    private int multiplier = 3; // CAUSE: = 3 -> = 4
    private int pings = 0;

    void ping() { // NOT
        pings++; // EDIT: pings++ -> pings += 5
    }

    int effectiveTimeout() {
        return Defaults.BASE_TIMEOUT_MS * multiplier;
    }
}
