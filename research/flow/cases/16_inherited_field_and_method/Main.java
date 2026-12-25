public class Main {
    public static void main(String[] args) {
        Follower follower = new Follower();
        follower.load();
        follower.countRound();
        System.out.println("zxid=" + follower.current()); // LOG
    }
}

class Peer {
    protected long zxid;
    protected int rounds;

    long current() {
        return zxid;
    }

    void countRound() { // NOT
        rounds += 1; // EDIT: += 1 -> += 2
    }
}

class Follower extends Peer {
    void load() {
        zxid = 0x10; // CAUSE: 0x10 -> 0x11
    }
}
