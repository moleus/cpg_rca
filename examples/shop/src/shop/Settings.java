package shop;

import java.io.IOException;
import java.io.Reader;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

class Settings {
    private int timeout = 3000;
    private String region = "eu";

    void load(Path file) throws IOException {
        Properties values = new Properties();
        try (Reader reader = Files.newBufferedReader(file)) {
            values.load(reader);
        }
        timeout = Integer.parseInt(values.getProperty("timeout.seconds"));
        region = values.getProperty("region", region);
    }

    int timeout() {
        return timeout;
    }

    void setTimeout(int value) {
        timeout = value;
    }

    String region() {
        return region;
    }
}
