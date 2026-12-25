public class Main {
    public static void main(String[] args) {
        Channel channel = ChannelFactory.create("data");
        Channel other = ChannelFactory.createIdle();
        System.out.println("open " + channel.address); // LOG
    }
}

class Channel {
    String address;
    int idle;
}

class ChannelFactory {
    static Channel create(String kind) {
        Channel channel = new Channel();
        channel.address = kind + "://10.0.0.1"; // CAUSE: "://10.0.0.1" -> "://10.0.0.2"
        return channel;
    }

    static Channel createIdle() { // NOT
        Channel channel = new Channel();
        channel.idle = 1; // EDIT: = 1 -> = 2
        return channel;
    }
}
