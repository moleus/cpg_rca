public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        Node node = new Node();
        configure(node);
        touch(node);
        LOG.info("port=" + node.getPort()); // LOG
    }

    static void configure(Node node) {
        node.setPort(8020); // CAUSE: 8020 -> 9000
    }

    static void touch(Node node) { // NOT
        node.setLabel("primary"); // EDIT: "primary" -> "backup"
    }
}

class Node {
    private int port;
    private String label;

    void setPort(int value) {
        this.port = value;
    }

    int getPort() {
        return port;
    }

    void setLabel(String value) {
        this.label = value;
    }
}
