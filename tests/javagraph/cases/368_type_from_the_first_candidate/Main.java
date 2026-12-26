import java.util.*;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        List<Second> items = List.of(new Second());
        LOG.info(Collections.max(items).get().label()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class First {
    Left get() {
        return new Left();
    }
}

class Second implements Comparable<Second> {
    Right get() {
        return new Right();
    }

    public int compareTo(Second o) {
        return 0;
    }
}

class Left {
    String label() {
        return "left";
    }
}

class Right {
    String label() {
        return "right"; // CAUSE: "right" -> "r"
    }
}
