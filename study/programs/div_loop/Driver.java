import java.util.Random;

public class Driver {
    public static void request(Random r) {
        new DivLoop().run(new int[][] {{1}, {2, 5}, {4, 5, 10}, {}}[r.nextInt(4)]);
    }
    public static final String NATURAL_METHOD = "DivLoop.ratio";

    public static void natural(Random r) {
        new DivLoop().run(new int[] {2, 0, 5});
    }
}
