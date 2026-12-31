import org.apache.commons.cli.*;

@SuppressWarnings("deprecation")
public class LogProbe {
    public static void main(String[] args) throws Exception {
        Options opts = new Options().addOption(Option.builder("n").hasArg().type(Number.class).build());
        for (String value : new String[]{"7", "text", "90", "none"}) {
            CommandLine line = new DefaultParser().parse(opts, new String[]{"-n", value});
            System.err.println("@case");
            Object actual = line.getOptionObject('n');
            if (Character.isDigit(value.charAt(0))) {
                if (!Long.valueOf(value).equals(actual)) throw new AssertionError();
            } else if (actual != null) throw new AssertionError();
        }
    }
}
