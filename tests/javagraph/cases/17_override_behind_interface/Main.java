public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Policy policy = new RackPolicy();
        policy.prepare();
        LOG.info("target=" + policy.choose(10)); // LOG
    }
}

interface Policy {
    void prepare();

    int choose(int blocks);
}

class BasePolicy implements Policy {
    protected int weight = 1;
    protected int prepared;

    public void prepare() { // NOT
        prepared = 1; // EDIT: = 1 -> = 2
    }

    public int choose(int blocks) {
        return blocks + weight;
    }
}

class RackPolicy extends BasePolicy {
    @Override
    public int choose(int blocks) {
        return blocks * 3; // CAUSE: * 3 -> * 4
    }
}
