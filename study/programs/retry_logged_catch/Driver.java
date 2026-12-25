import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new RetryLogged().run(r.nextInt(4));
    }
}
