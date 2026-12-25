public class Main {
    public static void main(String[] args) {
        Region region = new Region();
        new Balancer().reassign(region);
        new Auditor().visit(region);
        System.out.println("region server=" + region.server); // LOG
    }
}

class Region {
    String server = "rs1";
    int visits;
}

class Balancer {
    void reassign(Region region) {
        region.server = "rs7"; // CAUSE: "rs7" -> "rs2"
    }
}

class Auditor {
    void visit(Region region) { // NOT
        region.visits = region.visits + 1; // EDIT: + 1 -> + 2
    }
}
