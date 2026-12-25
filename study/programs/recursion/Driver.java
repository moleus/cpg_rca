import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new Recursion().run(r.nextInt(3));
    }
}
