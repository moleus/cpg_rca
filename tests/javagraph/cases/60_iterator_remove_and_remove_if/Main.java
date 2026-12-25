import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        Queue2 pending = new Queue2();
        pending.ids.addAll(List.of(1, 2, 3, 4, 5));
        pending.expire();
        pending.dropAcked();
        pending.sweep();
        System.out.println("pending=" + pending.ids); // LOG
    }
}

class Queue2 {
    final List<Integer> ids = new ArrayList<>();
    int sweeps;

    void expire() {
        ids.removeIf(id -> id < 2); // CAUSE: id < 2 -> id < 3
    }

    void dropAcked() {
        for (Iterator<Integer> it = ids.iterator(); it.hasNext(); ) {
            if (it.next() == 4) { // CAUSE: == 4 -> == 5
                it.remove();
            }
        }
    }

    void sweep() { // NOT
        sweeps++; // EDIT: sweeps++ -> sweeps--
    }
}
