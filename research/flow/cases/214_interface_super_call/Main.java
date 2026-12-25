public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new Both().hello()); // LOG
        new Third().hello();
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

interface Greeting {
    default String hello() {
        return "hello"; // CAUSE: "hello" -> "hi"
    }
}

interface Parting {
    default String hello() {
        return "bye";
    }
}

class Both implements Greeting, Parting {
    @Override
    public String hello() {
        return Greeting.super.hello() + "!";
    }
}

class Third implements Greeting {
    @Override
    public String hello() { // NOT
        return "third"; // EDIT: "third" -> "3"
    }
}
