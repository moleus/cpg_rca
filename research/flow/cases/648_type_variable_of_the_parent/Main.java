public class Main {
    public static void main(String[] args) {
        System.out.println(new Name("a").text()); // LOG
    }

    static String show(String value) {
        return "text"; // CAUSE: text -> string
    }

    static String show(Object value) { // NOT
        return "object"; // EDIT: object -> thing
    }
}

class Box<X> {
    X value;

    Box(X value) {
        this.value = value;
    }

    X get() {
        return value;
    }
}

class Name extends Box<String> {
    Name(String value) {
        super(value);
    }

    String text() {
        return Main.show(super.get());
    }
}
