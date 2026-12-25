import java.util.AbstractList;

public class Main {
    public static void main(String[] args) {
        AbstractList<Integer> window = new Window();
        ((Window) window).count();
        System.out.println("first=" + window.get(0)); // LOG
    }
}

class Window extends AbstractList<Integer> {
    private int counted;

    @Override
    public Integer get(int index) {
        return index + 10; // CAUSE: 10 -> 11
    }

    @Override
    public int size() {
        return 1;
    }

    void count() { // NOT
        counted++; // EDIT: counted++ -> counted--
    }
}
