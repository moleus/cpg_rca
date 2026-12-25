public class Main {
    public static void main(String[] args) {
        Session session = new Session();
        Session.Listener listener = session.new Listener();
        listener.expired();
        listener.ping();
        System.out.println("state=" + session.state); // LOG
    }
}

class Session {
    String state = "CONNECTED";
    int pings;

    class Listener {
        void expired() {
            state = "EXPIRED"; // CAUSE: "EXPIRED" -> "CLOSED"
        }

        void ping() { // NOT
            pings++; // EDIT: pings++ -> pings--
        }
    }
}
