import java.io.*;
import org.apache.flink.metrics.MetricConfig;
import org.apache.jute.BinaryInputArchive;

class Probe {
    public static void main(String[] args) throws IOException {
        for (int limit : new int[]{1024, 1 << 30}) {
            System.out.println("case jute_" + limit);
            byte[] data = new byte[20];
            data[3] = 16;
            var input = new DataInputStream(new ByteArrayInputStream(data));
            var archive = new BinaryInputArchive(input, limit, limit);
            try {
                System.out.println("result " + archive.readBuffer("field").length);
            } catch (IOException e) {
                System.out.println("result " + e.getMessage());
            }
        }
        for (Object port : new Object[]{"9999", 9999, null}) {
            System.out.println("case metric_" + (port == null ? "missing" : port.getClass().getSimpleName()));
            var config = new MetricConfig();
            if (port != null) config.put("port", port);
            System.out.println("result " + config.getString("port", "default"));
        }
    }
}
