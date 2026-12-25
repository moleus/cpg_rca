import java.util.Calendar;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        ping();
        LOG.info("r " + new Job().go(2)); // LOG
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Job extends Thread {
    int go(int width) {
        return select(Calendar.YEAR, width);
    }

    private int select(int field, int width) {
        return field + width; // CAUSE: field + width -> width
    }
}
