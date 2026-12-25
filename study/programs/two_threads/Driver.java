import java.util.Random;

public class Driver {
    public static void request(Random r) {
        try { new TwoThreads().run(); } catch (InterruptedException e) { throw new IllegalStateException(e); }
    }
}
