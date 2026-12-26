public class Main {
    static int parts = Config.parts();

    public static void main(String[] args) {
        String result = "ok";
        try {
            int size = 100 / parts;
            Config.used(size);
        } catch (ArithmeticException e) {
            result = "no parts";
        }
        System.out.println(result); // LOG
    }
}

class Config {
    static int seen;

    static int parts() {
        return 0; // CAUSE: 0 -> 4
    }

    static void used(int size) { // NOT
        seen = size; // EDIT: size -> size + 1
    }
}
