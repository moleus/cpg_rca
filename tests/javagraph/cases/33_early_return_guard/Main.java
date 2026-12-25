public class Main {
    static boolean safeMode;
    static int calls;

    public static void main(String[] args) {
        enterSafeMode();
        track();
        replicate("blk_1");
    }

    static void enterSafeMode() {
        safeMode = false; // CAUSE: = false -> = true
    }

    static void track() { // NOT
        calls++; // EDIT: calls++ -> calls += 4
    }

    static void replicate(String block) {
        if (safeMode) {
            return;
        }
        System.out.println("replicating " + block); // LOG
    }
}
