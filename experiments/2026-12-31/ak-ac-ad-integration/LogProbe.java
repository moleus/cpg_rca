import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import org.apache.commons.cli.*;

@SuppressWarnings("deprecation")
public class LogProbe {
    public static void main(String[] args) throws Exception {
        Options options = new Options().addOption(Option.builder("n").hasArg().type(Number.class).build());
        for (String value : new String[]{"7", "text"}) {
            CommandLine line = new DefaultParser().parse(options, new String[]{"-n", value});
            PrintStream original = System.err;
            var bytes = new ByteArrayOutputStream();
            Object answer;
            try (var capture = new PrintStream(bytes)) {
                System.setErr(capture);
                answer = line.getOptionObject('n');
            } finally {
                System.setErr(original);
            }
            long count = bytes.toString().lines().count();
            if ("7".equals(value)) {
                if (!Long.valueOf(7).equals(answer) || count != 0) throw new AssertionError();
            } else if (answer != null || count != 1) throw new AssertionError();
            System.out.println(count);
        }
    }
}
