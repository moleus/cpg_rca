public class Main {
    public static void main(String[] args) {
        Request request = new Request.Builder()
                .topic("events")
                .acks(1) // CAUSE: acks(1) -> acks(0)
                .clientId("c1")
                .build();
        System.out.println(request.topic + " acks=" + request.acks); // LOG
    }
}

class Request {
    final String topic;
    final int acks;
    final String clientId;

    Request(Builder b) {
        this.topic = b.topic;
        this.acks = b.acks;
        this.clientId = b.clientId;
    }

    static class Builder {
        String topic;
        int acks = -1;
        String clientId;

        Builder topic(String value) {
            topic = value;
            return this;
        }

        Builder acks(int value) {
            acks = value;
            return this;
        }

        Builder clientId(String value) { // NOT
            clientId = value; // EDIT: = value; -> = value + "x";
            return this;
        }

        Request build() {
            return new Request(this);
        }
    }
}
