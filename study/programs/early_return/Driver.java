import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new EarlyReturn().run(r.nextInt(3) - 1, r.nextInt(3) - 1);
    }
}
