import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new CrossTwo().run(r.nextInt(8));
    }
}
