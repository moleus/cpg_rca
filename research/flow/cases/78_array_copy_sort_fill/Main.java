import java.util.Arrays;

public class Main {
    public static void main(String[] args) {
        int[] source = new int[3];
        int[] target = new int[3];
        int[] scratch = new int[3];
        load(source);
        wipe(scratch);
        System.arraycopy(source, 0, target, 0, 3);
        Arrays.sort(target);
        System.out.println(Arrays.toString(target)); // LOG
    }

    static void load(int[] data) {
        Arrays.fill(data, 7);
        data[2] = 1; // CAUSE: = 1 -> = 9
    }

    static void wipe(int[] data) { // NOT
        Arrays.fill(data, 0); // EDIT: data, 0 -> data, 5
    }
}
