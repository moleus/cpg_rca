import java.util.Arrays;
import java.util.Comparator;

public class Main {
    public static void main(String[] args) {
        String[] names = {"bb", "a"};
        Arrays.sort(names, new Shorter());
        System.out.println("first " + names[0]); // LOG
    }
}

class Shorter implements Comparator<String> {
    static int calls;

    public int compare(String a, String b) {
        count();
        return a.length() - b.length(); // CAUSE: a.length() - b.length() -> b.length() - a.length()
    }

    static void count() { // NOT
        calls++; // EDIT: calls++ -> calls--
    }
}
