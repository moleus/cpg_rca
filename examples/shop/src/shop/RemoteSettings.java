package shop;

import java.util.logging.Logger;

class RemoteSettings {
    private static final Logger LOG = Logger.getLogger(RemoteSettings.class.getName());
    private final Settings settings;

    RemoteSettings(Settings settings) {
        this.settings = settings;
    }

    void refresh(String answer) {
        LOG.info("Settings come from the remote service");
        for (String line : answer.split(",")) {
            String[] pair = line.split("=");
            if (pair[0].equals("timeout")) {
                settings.setTimeout(Integer.parseInt(pair[1]));
            }
        }
    }
}
