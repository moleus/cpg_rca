public class Main {
    public static void main(String[] args) {
        Serializer serializer = create();
        System.out.println(serializer.encode("v")); // LOG
    }

    static Serializer create() {
        return new JsonSerializer();
    }
}

interface Serializer {
    String encode(String value);
}

class JsonSerializer implements Serializer {
    @Override
    public String encode(String value) {
        return "{" + value + "}"; // CAUSE: "}" -> "]"
    }
}

class AvroSerializer implements Serializer {
    @Override
    public String encode(String value) { // NOT
        return "avro:" + value; // EDIT: "avro:" -> "bin:"
    }
}
