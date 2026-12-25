import java.util.Comparator;
import java.util.TreeSet;

public class Main {
    public static void main(String[] args) {
        ByLoad byLoad = new ByLoad();
        TreeSet<Integer> nodes = new TreeSet<Integer>(byLoad);
        nodes.add(4);
        nodes.add(9);
        byLoad.seen();
        System.out.println("first=" + nodes.first()); // LOG
    }
}

class ByLoad implements Comparator<Integer> {
    int seen;

    @Override
    public int compare(Integer a, Integer b) {
        return a - b; // CAUSE: a - b -> b - a
    }

    void seen() { // NOT
        seen++; // EDIT: seen++ -> seen--
    }
}
