public class Main {
    public static void main(String[] args) {
        Config config = new Config();
        System.out.println("on=" + config.isEnabled(Feature.SORT)); // LOG
    }
}

enum Feature { SORT }

enum Reading { STRICT }

class Base {
    int bits = 2;

    boolean isEnabled(Feature f) {
        return bits > 1; // CAUSE: > 1 -> > 5
    }
}

class Config extends Base {
    boolean isEnabled(Reading r) { // NOT
        return bits > 7; // EDIT: > 7 -> > 0
    }
}
