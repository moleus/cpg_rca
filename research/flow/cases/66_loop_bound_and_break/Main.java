public class Main {
    static int ticks;

    public static void main(String[] args) {
        int attempts = 0;
        for (int i = 0; i < maxRetries(); i++) {
            tick();
            attempts++;
            if (succeeded(i)) {
                break;
            }
        }
        System.out.println("attempts=" + attempts); // LOG
    }

    static int maxRetries() {
        return 10; // CAUSE: 10 -> 2
    }

    static boolean succeeded(int i) {
        return i == 3; // CAUSE: == 3 -> == 4
    }

    static void tick() { // NOT
        ticks++; // EDIT: ticks++ -> ticks--
    }
}
