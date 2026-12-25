public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Level level = pick();
        level.hit();
        LOG.info("level " + level + " replicas=" + level.replicas); // LOG
    }

    static Level pick() {
        return Level.ALL; // CAUSE: Level.ALL -> Level.ONE
    }
}

enum Level {
    ONE(1),
    ALL(3); // CAUSE: ALL(3) -> ALL(5)

    final int replicas;
    private int hits;

    Level(int replicas) {
        this.replicas = replicas;
    }

    void hit() { // NOT
        hits++; // EDIT: hits++ -> hits += 2
    }
}
