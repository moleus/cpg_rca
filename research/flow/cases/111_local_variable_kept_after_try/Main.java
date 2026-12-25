public class Main {
    static int guess() {
        return 4; // CAUSE: 4 -> 5
    }

    static int read(int[] data) {
        return data[3];
    }

    static int unused(int[] data) { // NOT
        return data[1]; // EDIT: data[1] -> data[0]
    }

    public static void main(String[] args) {
        int value = guess();
        try {
            value = read(new int[] {1, 2});
        } catch (ArrayIndexOutOfBoundsException e) {
            value += 1; // CAUSE: value += 1 -> value += 2
        }
        System.out.println("value=" + value); // LOG
    }
}
