import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        Isr isr = new Isr();
        isr.join(1);
        isr.join(2); // CAUSE: join(2) -> join(3)
        isr.recordFetch();
        System.out.println("isr=" + isr.members); // LOG
    }
}

class Isr {
    final List<Integer> members = new ArrayList<>();
    private int fetches;

    void join(int id) {
        members.add(id);
    }

    void recordFetch() { // NOT
        fetches++; // EDIT: fetches++ -> fetches--
    }
}
