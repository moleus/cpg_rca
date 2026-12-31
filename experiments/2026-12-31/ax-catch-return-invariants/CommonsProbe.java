import org.apache.commons.cli.*;

public class CommonsProbe {
    public static void main(String[] args) throws Exception {
        Options opts = new Options();
        opts.addOption(Option.builder("n").hasArg().type(Number.class).build());
        for (String s : new String[]{"4", "bad", "19", "x"}) {
            CommandLine cmd = new DefaultParser().parse(opts, new String[]{"-n", s});
            Object value = cmd.getOptionObject('n');
            if (Character.isDigit(s.charAt(0))) {
                if (((Number) value).longValue() != Long.parseLong(s)) throw new AssertionError();
                System.out.println("normal");
            } else {
                if (value != null) throw new AssertionError();
                System.out.println("catch");
            }
        }
    }
}
