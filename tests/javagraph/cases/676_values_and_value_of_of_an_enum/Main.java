public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        new Parcel().fill("x");
        LOG.info(Color.values()[0].own + Color.valueOf("BLUE").own); // LOG
    }
}

enum Color {
    RED(Paint.mix()), BLUE("b");

    final String own;

    Color(String own) {
        this.own = own;
    }
}

class Paint {
    static String mix() {
        return "r"; // CAUSE: "r" -> "q"
    }
}

class Parcel {
    String own;

    void fill(String x) { // NOT
        own = x; // EDIT: x -> x + "y"
    }
}
