public class Main {
    public static void main(String[] args) {
        Named node = new DataNode();
        node.register();
        System.out.println(node.display()); // LOG
    }
}

interface Named {
    String id();

    default String display() {
        return "node " + id(); // CAUSE: "node " -> "host "
    }

    void register();
}

class DataNode implements Named {
    private int registrations;

    @Override
    public String id() {
        return "dn-4"; // CAUSE: "dn-4" -> "dn-5"
    }

    @Override
    public void register() { // NOT
        registrations++; // EDIT: registrations++ -> registrations--
    }
}
