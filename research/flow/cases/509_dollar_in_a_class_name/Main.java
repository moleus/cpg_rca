import static guard.$Gson$Preconditions.check;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        check(args.length == 0);
        ping();
        LOG.info("state " + guard.$Gson$Preconditions.state); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
