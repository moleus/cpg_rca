public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        var worker = switch (mode()) {
            case 1 -> new W1();
            default -> new W2();
        };
        LOG.info(worker.work()); // LOG
        ping();
    }

    static int mode() {
        return 2; // CAUSE: return 2 -> return 1
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
interface Worker {
    String work();
}

class W1 implements Worker {
    public String work() {
        return "w1";
    }
}

class W2 implements Worker {
    public String work() {
        return "w2"; // CAUSE: "w2" -> "x2"
    }
}

class W3 implements Worker {
    public String work() {
        return "w3";
    }
}

class W4 implements Worker {
    public String work() {
        return "w4";
    }
}

class W5 implements Worker {
    public String work() {
        return "w5";
    }
}

class W6 implements Worker {
    public String work() {
        return "w6";
    }
}

class W7 implements Worker {
    public String work() {
        return "w7";
    }
}

class W8 implements Worker {
    public String work() {
        return "w8";
    }
}
