import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new TryFinally().run(r.nextInt(10));
    }
}
