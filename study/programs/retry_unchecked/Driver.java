import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new RetryUnchecked().run(r.nextInt(10) < 7 ? 0 : r.nextInt(4));
    }
}
