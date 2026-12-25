import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new NpeHelper().run(r.nextBoolean() ? "a" : "b");
    }
    public static final String NATURAL_METHOD = "NpeHelper.length";

    public static void natural(Random r) {
        new NpeHelper().run("missing");
    }
}
