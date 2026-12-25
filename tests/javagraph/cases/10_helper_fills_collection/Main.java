import java.util.ArrayList;
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> plan = new ArrayList<>();
        List<String> audit = new ArrayList<>();
        collect(plan);
        collectAudit(audit);
        System.out.println("plan " + plan); // LOG
    }

    static void collect(List<String> out) {
        out.add("flush"); // CAUSE: "flush" -> "compact"
    }

    static void collectAudit(List<String> out) { // NOT
        out.add("seen"); // EDIT: "seen" -> "unseen"
    }
}
