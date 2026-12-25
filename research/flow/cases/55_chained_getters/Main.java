public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Context context = new Context(new Cluster(new Controller()));
        elect(context);
        touch(context);
        LOG.info("controller " + context.getCluster().getController().getId()); // LOG
    }

    static void elect(Context context) {
        Controller controller = context.getCluster().getController();
        controller.setId(101); // CAUSE: 101 -> 102
    }

    static void touch(Context context) { // NOT
        context.getCluster().getController().setVersion(2); // EDIT: (2) -> (3)
    }
}

class Context {
    private final Cluster cluster;

    Context(Cluster cluster) {
        this.cluster = cluster;
    }

    Cluster getCluster() {
        return cluster;
    }
}

class Cluster {
    private final Controller controller;

    Cluster(Controller controller) {
        this.controller = controller;
    }

    Controller getController() {
        return controller;
    }
}

class Controller {
    private int id;
    private int version;

    void setId(int value) {
        id = value;
    }

    int getId() {
        return id;
    }

    void setVersion(int value) {
        version = value;
    }
}
