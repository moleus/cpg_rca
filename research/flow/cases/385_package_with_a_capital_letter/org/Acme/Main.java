package org.Acme;

public class Main {
    static final Logger LOG = new Logger();

    public static void main(String[] args) {
        LOG.info(org.Acme.tool.Item.label()); // LOG
        ping();
    }

    static void ping() { // NOT
        int n = 0; // EDIT: = 0 -> = 1
    }
}
