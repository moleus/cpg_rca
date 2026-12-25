import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new LoopOtherLog().run(r.nextInt(4));
    }
}
