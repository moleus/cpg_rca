public class Main {
    public static void main(String[] args) {
        Follower follower = new Follower();
        follower.ping();
        System.out.println("role=" + follower.role); // LOG
    }
}

class Peer {
    String role;
    int pings;

    Peer() {
        role = initial();
    }

    String initial() {
        return "looking"; // CAUSE: "looking" -> "observing"
    }

    void ping() { // NOT
        pings++; // EDIT: pings++ -> pings--
    }
}

class Follower extends Peer {
    Follower() {
        pings = 0;
    }
}
