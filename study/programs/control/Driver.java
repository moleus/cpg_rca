import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new Control().run(r.nextBoolean());
    }
}
