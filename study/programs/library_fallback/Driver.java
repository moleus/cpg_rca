import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new LibraryFallback().run(r.nextInt(10) == 0 ? "not an address" : "http://localhost");
    }
}
