package shop;

import java.util.logging.Logger;

class Sender {
    private static final Logger LOG = Logger.getLogger(Sender.class.getName());
    private final Settings settings;
    private final Network network;
    private final Statistics statistics;

    Sender(Settings settings, Network network, Statistics statistics) {
        this.settings = settings;
        this.network = network;
        this.statistics = statistics;
    }

    void deliver(String order) {
        LOG.info("Delivery of " + order + " starts");
        int limit = settings.timeout();
        boolean sent = network.send(order, limit);
        statistics.add(order, sent);
        if (!sent) {
            LOG.severe("Timeout, order " + order + " is not delivered after " + limit + " ms");
        }
    }
}
