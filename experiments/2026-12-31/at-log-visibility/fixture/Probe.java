public class Probe {
    static int wrapper(String value) {
        return read(value);
    }

    static int read(String value) {
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException ex) {
            System.err.println("bad input");
            return 0;
        }
    }
}
