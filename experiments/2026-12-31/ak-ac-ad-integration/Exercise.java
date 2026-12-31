import org.apache.commons.cli.*;

@SuppressWarnings("deprecation")
public class Exercise {
    public static void main(String[] args) throws Exception {
        for (Parser parser : new Parser[]{new BasicParser(), new GnuParser(), new PosixParser()}) {
            Options options = new Options().addOption("a", false, "example");
            CommandLine result = parser.parse(options, new String[]{"-a"});
            if (!result.hasOption("a")) throw new AssertionError();
        }
        System.out.println("OK");
    }
}
