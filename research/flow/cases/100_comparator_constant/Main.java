import java.util.Comparator;
import java.util.TreeSet;

public class Main {
    public static void main(String[] args) {
        TreeSet<String> names = new TreeSet<>(Names.ORDER);
        names.add("bb");
        names.add("a");
        System.out.println("first=" + names.first()); // LOG
    }
}

class Names {
    static final Comparator<String> ORDER = new Comparator<String>() {
        @Override
        public int compare(String a, String b) {
            return a.length() - b.length(); // CAUSE: a.length() - b.length() -> b.length() - a.length()
        }
    };

    static int order(String a, String b) { // NOT
        return a.compareTo(b); // EDIT: a.compareTo(b) -> b.compareTo(a)
    }
}
