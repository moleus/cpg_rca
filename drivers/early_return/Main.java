public class Main {
    public static void main(String[] args) {
        for (int a = -1; a <= 1; a += 2) for (int b = -1; b <= 1; b += 2) { System.err.println("### EarlyReturn"); new EarlyReturn().run(a, b); }
    }
}
