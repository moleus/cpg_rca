public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        User user = find();
        String state = "none";
        try {
            user.touch();
            state = "some";
        } catch (NullPointerException e) {
            ping();
        }
        LOG.info(state); // LOG
    }

    static User find() {
        return new User(); // CAUSE: new User() -> null
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class User {
    void touch() {
    }
}
