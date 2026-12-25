import java.lang.reflect.Method;

public class Main {
    public static void main(String[] args) throws Exception {
        Object rate = Jobs.class.getDeclaredMethod("nightly").invoke(null);
        Method other = Jobs.class.getDeclaredMethod("hourly");
        System.out.println("rate=" + rate + " " + other.getName()); // LOG
    }
}

class Jobs {
    static int nightly() {
        return 4; // CAUSE: 4 -> 5
    }

    static int hourly() {
        return 24;
    }

    static int weekly() { // NOT
        return 1; // EDIT: 1 -> 2
    }
}
