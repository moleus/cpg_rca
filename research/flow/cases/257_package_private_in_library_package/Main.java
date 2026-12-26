package org.sample;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(new Greeter().greet()); // LOG
    }
}

class Greeter extends Greeting {
    String word() {
        return "hello"; // CAUSE: "hello" -> "bye"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
