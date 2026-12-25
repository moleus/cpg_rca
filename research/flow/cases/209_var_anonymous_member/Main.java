public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        var holder = new Object() {
            String text = "none";

            void fill() {
                text = source();
            }
        };
        holder.fill();
        LOG.info(holder.text); // LOG
        ping();
    }

    static String source() {
        return "full"; // CAUSE: "full" -> "half"
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
