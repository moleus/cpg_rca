public class Main {
    static int first() { // NOT
        return 4; // EDIT: 4 -> 5
    }

    static int second() {
        return 6; // CAUSE: 6 -> 7
    }

    static int third(int x) {
        return x * 2; // CAUSE: x * 2 -> x * 3
    }

    public static void main(String[] args) {
        int value = first();
        value = second();
        value = third(value);
        int limit = 1;
        for (int i = 0; i < 2; i++) {
            limit = limit + step(i);
        }
        System.out.println("value=" + value + " limit=" + limit); // LOG
    }

    static int step(int i) {
        return i + 1; // CAUSE: i + 1 -> i + 2
    }
}
