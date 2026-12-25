public class Main {
    public static void main(String[] args) throws Exception {
        String result = "done";
        try {
            Job.class.getMethod("accept").invoke(null);
        } catch (ReflectiveOperationException e) {
            result = "failed";
        }
        System.out.println(result); // LOG
        idle();
    }

    static void idle() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}

class Job {
    static int size = 1;

    public static void accept() {
        if (size > 1) { // CAUSE: size > 1 -> size > 0
            throw new IllegalStateException();
        }
    }
}
