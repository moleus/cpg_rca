package port;

public interface Port<T> {
    String send(String value);
    String send(int value);
    T echo(T value);

    default String banner() {
        return "port.Port.banner:java.lang.String()";
    }
}
