package shop;

import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.logging.Logger;

public class Main {
    private static final Logger LOG = Logger.getLogger(Main.class.getName());

    public static void main(String[] args) throws IOException {
        LOG.info("Shop starts");
        Settings settings = new Settings();
        settings.load(Path.of(args[0]));
        if (args.length > 1) {
            new RemoteSettings(settings).refresh(args[1]);
        }
        Statistics statistics = new Statistics();
        Sender sender = new Sender(settings, new Network(), statistics);
        for (String order : List.of("A-17", "B-4")) {
            sender.deliver(order);
        }
        statistics.print();
    }
}
