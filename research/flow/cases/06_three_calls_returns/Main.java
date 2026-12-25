public class Main {
    public static void main(String[] args) {
        warmUp();
        int leaders = first();
        System.out.println("leaders=" + leaders); // LOG
    }

    static int first() {
        return second() + 1;
    }

    static int second() {
        return third() * 2;
    }

    static int third() {
        int base = 20; // CAUSE: = 20 -> = 21
        return base;
    }

    static void warmUp() { // NOT
        int sum = 0;
        for (int i = 0; i < 10; i++) {
            sum += i; // EDIT: += i -> += 2 * i
        }
    }
}
