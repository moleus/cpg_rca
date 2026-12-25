package shop;

import java.util.HashMap;
import java.util.Map;

class Network {
    private static final int LATENCY = 40;
    private final Map<String, Integer> sizes = new HashMap<>();

    boolean send(String order, int limit) {
        sizes.put(order, order.length());
        int needed = LATENCY + sizes.get(order) * 10;
        return needed <= limit;
    }
}
