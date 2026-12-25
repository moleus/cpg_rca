public class Main {
    public static void main(String[] args) {
        Codec.FAST.note();
        System.out.println("size=" + Codec.FAST.encode(4)); // LOG
    }
}

class Codec {
    static final Codec FAST = new Codec();
    int notes;

    int encode(int n) {
        return n + 1; // CAUSE: n + 1 -> n + 2
    }

    void note() { // NOT
        notes++; // EDIT: notes++ -> notes--
    }
}
