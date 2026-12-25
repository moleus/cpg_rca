import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        Replicas replicas = new Replicas();
        replicas.add("b1");
        replicas.add("b2");
        replicas.remove("b2");
        replicas.audit();
        System.out.println("members=" + replicas.members + " version=" + replicas.version); // LOG
    }
}

class Replicas {
    final List<String> members = new ArrayList<>();
    int version;
    int audits;

    void add(String id) {
        members.add(id);
        version++;
    }

    void remove(String id) {
        members.remove(id);
        /*fix*/ // CAUSE: /*fix*/ -> version++;
    }

    void audit() { // NOT
        audits++; // EDIT: audits++ -> audits--
    }
}
