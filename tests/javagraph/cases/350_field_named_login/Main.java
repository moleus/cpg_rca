public class Main {
    static final Logger LOG = new Logger();
    static final Login login = new Login();

    public static void main(String[] args) {
        String who = login.audit("a");
        LOG.info(who); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Login {
    String audit(String name) {
        return name + "!"; // CAUSE: "!" -> "?"
    }
}
